using System.Runtime.CompilerServices;
using Docker.DotNet;
using Docker.DotNet.Models;
using EthicalHacking.Core.Entities;
using EthicalHacking.Core.Interfaces;
using EthicalHacking.Core.Manifests;
using EthicalHacking.Core.Options;
using EthicalHacking.Core.Security;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace EthicalHacking.Infrastructure.Orchestration;

public sealed class DockerOrchestratorDriver : IOrchestratorDriver, IDisposable
{
    private readonly DockerOptions _dockerOpts;
    private readonly RangeOptions _rangeOpts;
    private readonly ILogger<DockerOrchestratorDriver> _logger;
    private readonly DockerClient _client;

    public DockerOrchestratorDriver(
        IOptions<DockerOptions> dockerOptions,
        IOptions<RangeOptions> rangeOptions,
        ILogger<DockerOrchestratorDriver> logger)
    {
        _dockerOpts = dockerOptions.Value;
        _rangeOpts = rangeOptions.Value;
        _logger = logger;
        _client = new DockerClientConfiguration(new Uri(_dockerOpts.Endpoint)).CreateClient();
    }

    public RuntimeDriverType DriverType => RuntimeDriverType.Docker;

    public async Task<LaunchResult> StartAsync(
        LabInstance instance,
        Challenge challenge,
        ChallengeManifest manifest,
        PortLease lease,
        string? dynamicFlag,
        CancellationToken ct)
    {
        var shortId = instance.ShortId;
        var subnets = SubnetSlicer.SliceForSlot(_rangeOpts.LabCidrBase, lease.SubnetSlot);
        var edgeNetName = $"eh-inst-{shortId}-edge";
        var internalNetName = $"eh-inst-{shortId}-internal";
        var isTcp = manifest.Runtime.Protocol.Equals("tcp", StringComparison.OrdinalIgnoreCase);
        string? flagVolumeName = null;

        try
        {
            // 1. Create isolated internal networks using deterministic /29 IPAM pools.
            await CreateIsolatedNetworkAsync(internalNetName, shortId, subnets.InternalCidr, subnets.InternalGateway, internalOnly: true, disableIcc: false, ct);

            string entryNetworkName;
            if (isTcp)
            {
                await EnsureTcpEdgeNetworkAsync(ct);
                entryNetworkName = _dockerOpts.TcpEdgeNetworkName;
            }
            else
            {
                await CreateIsolatedNetworkAsync(edgeNetName, shortId, subnets.EdgeCidr, subnets.EdgeGateway, internalOnly: true, disableIcc: false, ct);
                entryNetworkName = edgeNetName;
            }

            // 2. Seed dynamic file flag via 1s ephemeral flag-init container so running apps keep ReadOnlyRootfs=true and zero EH_FLAG env.
            if (manifest.Flag.Mode.Equals("dynamic_file", StringComparison.OrdinalIgnoreCase) && !string.IsNullOrEmpty(dynamicFlag))
            {
                flagVolumeName = $"eh-flag-{shortId}";
                await _client.Volumes.CreateAsync(new VolumesCreateParameters
                {
                    Name = flagVolumeName,
                    Labels = new Dictionary<string, string>
                    {
                        ["eh.managed"] = "true",
                        ["eh.instance_id"] = shortId
                    }
                }, ct);

                var targetUser = manifest.Runtime.Services
                    .FirstOrDefault(s => string.Equals(s.Name, manifest.Flag.FlagTargetService, StringComparison.Ordinal))?.User;
                await RunFlagInitContainerAsync(shortId, flagVolumeName, dynamicFlag, targetUser, ct);
            }

            // 3. Start non-entry internal services first (e.g. DB, mock-imds, minio).
            var createdServices = new List<string>();
            var orderedServices = OrderServices(manifest.Runtime.Services);
            var internalServices = orderedServices.Where(s => !string.Equals(s.Name, manifest.Runtime.EntryService, StringComparison.Ordinal)).ToList();
            var entrySvc = orderedServices.First(s => string.Equals(s.Name, manifest.Runtime.EntryService, StringComparison.Ordinal));

            foreach (var svc in internalServices)
            {
                await CreateAndStartServiceAsync(svc, shortId, entryNetworkName, internalNetName, flagVolumeName, manifest.Flag.FlagTargetService, isEntry: false, lease.HostPort, manifest.Runtime.EntryPort, isTcp, ct);
                createdServices.Add(svc.Name);
            }

            // 4. Execute ephemeral datastore_init steps before starting entry_service.
            foreach (var step in manifest.Runtime.InitSteps)
            {
                await RunDatastoreInitStepAsync(step, shortId, entryNetworkName, internalNetName, dynamicFlag, ct);
            }

            // 5. Start entry service and attach eh-caddy to per-instance internal edge net for HTTP labs.
            await CreateAndStartServiceAsync(entrySvc, shortId, entryNetworkName, internalNetName, flagVolumeName, manifest.Flag.FlagTargetService, isEntry: true, lease.HostPort, manifest.Runtime.EntryPort, isTcp, ct);
            createdServices.Add(entrySvc.Name);

            if (!isTcp)
            {
                await AttachCaddyToEdgeNetworkAsync(edgeNetName, ct);
            }

            var hostHeader = $"{shortId}.labs.{_rangeOpts.LabDomain}";
            var entryContainerAlias = $"eh-inst-{shortId}-{entrySvc.Name}";
            var upstreamTarget = isTcp ? $"127.0.0.1:{lease.HostPort}" : $"{entryContainerAlias}:{manifest.Runtime.EntryPort}";
            var accessUrl = isTcp
                ? $"tcp://127.0.0.1:{lease.HostPort}"
                : BuildHttpAccessUrl(hostHeader);

            return new LaunchResult($"docker:{shortId}", upstreamTarget, hostHeader, accessUrl);
        }
        catch
        {
            await CleanupByShortIdAsync(shortId, CancellationToken.None);
            throw;
        }
    }

    public Task StopAsync(LabInstance instance, CancellationToken ct) =>
        CleanupByShortIdAsync(instance.ShortId, ct);

    public async Task<string> GetRuntimeStatusAsync(LabInstance instance, CancellationToken ct)
    {
        var containers = await _client.Containers.ListContainersAsync(new ContainersListParameters
        {
            All = true,
            Filters = new Dictionary<string, IDictionary<string, bool>>
            {
                ["label"] = new Dictionary<string, bool> { [$"eh.instance_id={instance.ShortId}"] = true }
            }
        }, ct);

        if (containers.Count == 0) return "missing";
        return containers.All(c => c.State == "running") ? "running" : string.Join(",", containers.Select(c => $"{c.Names.FirstOrDefault()}:{c.State}"));
    }

    public async IAsyncEnumerable<string> StreamLogsAsync(LabInstance instance, [EnumeratorCancellation] CancellationToken ct)
    {
        var containers = await _client.Containers.ListContainersAsync(new ContainersListParameters
        {
            All = true,
            Filters = new Dictionary<string, IDictionary<string, bool>>
            {
                ["label"] = new Dictionary<string, bool> { [$"eh.instance_id={instance.ShortId}"] = true }
            }
        }, ct);

        foreach (var c in containers)
        {
            using var stream = await _client.Containers.GetContainerLogsAsync(c.ID, tty: false, new ContainerLogsParameters
            {
                ShowStdout = true,
                ShowStderr = true,
                Tail = "100"
            }, ct);
            var (stdout, stderr) = await stream.ReadOutputToEndAsync(ct);
            var name = c.Names.FirstOrDefault()?.TrimStart('/') ?? c.ID[..12];
            foreach (var line in (stdout + "\n" + stderr).Split('\n', StringSplitOptions.RemoveEmptyEntries))
            {
                yield return $"[{name}] {line.TrimEnd('\r')}";
            }
        }
    }

    public async Task<IReadOnlyList<string>> ListManagedRefsAsync(CancellationToken ct)
    {
        var refs = new HashSet<string>(StringComparer.Ordinal);
        var containers = await _client.Containers.ListContainersAsync(new ContainersListParameters
        {
            All = true,
            Filters = new Dictionary<string, IDictionary<string, bool>>
            {
                ["label"] = new Dictionary<string, bool> { ["eh.managed=true"] = true }
            }
        }, ct);
        foreach (var c in containers)
        {
            if (c.Labels.TryGetValue("eh.instance_id", out var sid)) refs.Add($"docker:{sid}");
        }

        var nets = await _client.Networks.ListNetworksAsync(new NetworksListParameters(), ct);
        foreach (var n in nets)
        {
            if (n.Labels is not null && n.Labels.TryGetValue("eh.managed", out var m) && m == "true" &&
                n.Labels.TryGetValue("eh.instance_id", out var sid))
            {
                refs.Add($"docker:{sid}");
            }
        }

        return refs.ToList();
    }

    public Task CleanupOrphanRefAsync(string runtimeRef, CancellationToken ct)
    {
        var shortId = runtimeRef.StartsWith("docker:", StringComparison.Ordinal) ? runtimeRef["docker:".Length..] : runtimeRef;
        return CleanupByShortIdAsync(shortId, ct);
    }

    private async Task CreateIsolatedNetworkAsync(
        string name,
        string shortId,
        string subnet,
        string gateway,
        bool internalOnly,
        bool disableIcc,
        CancellationToken ct)
    {
        var options = new Dictionary<string, string>();
        if (disableIcc)
        {
            options["com.docker.network.bridge.enable_icc"] = "false";
        }

        await _client.Networks.CreateNetworkAsync(new NetworksCreateParameters
        {
            Name = name,
            Driver = "bridge",
            Internal = internalOnly,
            CheckDuplicate = true,
            Options = options,
            IPAM = new IPAM
            {
                Driver = "default",
                Config =
                [
                    new IPAMConfig { Subnet = subnet, Gateway = gateway }
                ]
            },
            Labels = new Dictionary<string, string>
            {
                ["eh.managed"] = "true",
                ["eh.instance_id"] = shortId
            }
        }, ct);
    }

    private async Task EnsureTcpEdgeNetworkAsync(CancellationToken ct)
    {
        var existing = await _client.Networks.ListNetworksAsync(new NetworksListParameters(), ct);
        if (existing.Any(n => n.Name == _dockerOpts.TcpEdgeNetworkName)) return;

        await _client.Networks.CreateNetworkAsync(new NetworksCreateParameters
        {
            Name = _dockerOpts.TcpEdgeNetworkName,
            Driver = "bridge",
            Internal = false,
            Options = new Dictionary<string, string> { ["com.docker.network.bridge.enable_icc"] = "false" },
            Labels = new Dictionary<string, string> { ["eh.system"] = "true" }
        }, ct);
    }

    private async Task RunFlagInitContainerAsync(string shortId, string volumeName, string flag, string? targetUser, CancellationToken ct)
    {
        var owner = !string.IsNullOrWhiteSpace(targetUser)
            && System.Text.RegularExpressions.Regex.IsMatch(targetUser, "^[0-9]+:[0-9]+$")
            ? targetUser
            : "1000:1000";
        var initName = $"eh-inst-{shortId}-flag-init";
        var createResp = await _client.Containers.CreateContainerAsync(new CreateContainerParameters
        {
            Name = initName,
            Image = _dockerOpts.FlagInitImage,
            Env = [$"EH_FLAG={flag}"],
            Cmd = ["sh", "-c", $"printf '%s' \"$EH_FLAG\" > /flag/eh_flag && chmod 0400 /flag/eh_flag && chown {owner} /flag/eh_flag && test -s /flag/eh_flag"],
            Labels = new Dictionary<string, string> { ["eh.managed"] = "true", ["eh.instance_id"] = shortId },
            HostConfig = new HostConfig
            {
                ReadonlyRootfs = false,
                CapDrop = ["ALL"],
                CapAdd = ["CHOWN"],
                SecurityOpt = ["no-new-privileges:true"],
                Memory = 64 * 1024 * 1024,
                PidsLimit = 32,
                Mounts =
                [
                    new Mount { Type = "volume", Source = volumeName, Target = "/flag", ReadOnly = false }
                ]
            }
        }, ct);

        try
        {
            await _client.Containers.StartContainerAsync(createResp.ID, new ContainerStartParameters(), ct);
            var wait = await _client.Containers.WaitContainerAsync(createResp.ID, ct);
            if (wait.StatusCode != 0)
            {
                throw new InvalidOperationException($"flag-init exited with status code {wait.StatusCode}.");
            }
        }
        finally
        {
            await _client.Containers.RemoveContainerAsync(createResp.ID, new ContainerRemoveParameters { Force = true }, ct);
        }
    }

    private async Task RunDatastoreInitStepAsync(
        InitStepSpec step,
        string shortId,
        string edgeNetName,
        string internalNetName,
        string? dynamicFlag,
        CancellationToken ct)
    {
        var containerName = $"eh-inst-{shortId}-init-{step.Name}";
        var envList = (step.Env ?? new Dictionary<string, string>())
            .Select(kv => $"{kv.Key}={kv.Value}")
            .ToList();
        if (step.ReceivesFlag && !string.IsNullOrEmpty(dynamicFlag))
        {
            envList.Add($"EH_FLAG={dynamicFlag}");
        }

        var netName = step.NetworkTier.Equals("edge", StringComparison.OrdinalIgnoreCase) ? edgeNetName : internalNetName;
        var createResp = await _client.Containers.CreateContainerAsync(new CreateContainerParameters
        {
            Name = containerName,
            Image = step.Image,
            Cmd = step.Command,
            Env = envList,
            Labels = new Dictionary<string, string> { ["eh.managed"] = "true", ["eh.instance_id"] = shortId },
            HostConfig = new HostConfig
            {
                NetworkMode = netName,
                CapDrop = ["ALL"],
                SecurityOpt = ["no-new-privileges:true"],
                Memory = 128 * 1024 * 1024,
                PidsLimit = 64
            }
        }, ct);

        try
        {
            await _client.Containers.StartContainerAsync(createResp.ID, new ContainerStartParameters(), ct);
            var wait = await _client.Containers.WaitContainerAsync(createResp.ID, ct);
            if (wait.StatusCode != 0)
            {
                throw new InvalidOperationException($"Init step '{step.Name}' failed with exit code {wait.StatusCode}.");
            }
        }
        finally
        {
            await _client.Containers.RemoveContainerAsync(createResp.ID, new ContainerRemoveParameters { Force = true }, ct);
        }
    }

    private async Task CreateAndStartServiceAsync(
        ServiceAllowlistSpec svc,
        string shortId,
        string edgeNetName,
        string internalNetName,
        string? flagVolumeName,
        string? flagTargetService,
        bool isEntry,
        int hostPort,
        int entryPort,
        bool isTcp,
        CancellationToken ct)
    {
        var containerName = $"eh-inst-{shortId}-{svc.Name}";
        var primaryNet = svc.NetworkTier.Equals("internal", StringComparison.OrdinalIgnoreCase) ? internalNetName : edgeNetName;

        var mounts = new List<Mount>();
        if (!string.IsNullOrEmpty(flagVolumeName) && string.Equals(svc.Name, flagTargetService, StringComparison.Ordinal))
        {
            mounts.Add(new Mount { Type = "volume", Source = flagVolumeName, Target = "/run/secrets", ReadOnly = true });
        }

        var tmpfs = new Dictionary<string, string>();
        foreach (var dir in svc.WritableTmpfs ?? [])
        {
            tmpfs[dir] = "rw,noexec,nosuid,size=64m";
        }

        var hostConfig = BuildServiceHostConfig(svc, primaryNet, mounts, tmpfs);

        var exposedPorts = new Dictionary<string, EmptyStruct>();
        if (isEntry && isTcp)
        {
            var key = $"{entryPort}/tcp";
            exposedPorts[key] = default;
            hostConfig.PortBindings = new Dictionary<string, IList<PortBinding>>
            {
                [key] = [new PortBinding { HostIP = "127.0.0.1", HostPort = hostPort.ToString() }]
            };
        }

        var envList = (svc.Env ?? new Dictionary<string, string>())
            .Where(kv => !kv.Key.Equals("EH_FLAG", StringComparison.OrdinalIgnoreCase))
            .Select(kv => $"{kv.Key}={kv.Value}")
            .ToList();

        var aliases = new List<string> { svc.Name, containerName };
        if (svc.NetworkAliases is not null)
        {
            aliases.AddRange(svc.NetworkAliases);
        }

        var createParams = new CreateContainerParameters
        {
            Name = containerName,
            Image = svc.Image,
            Cmd = svc.Command,
            Env = envList,
            User = svc.User,
            ExposedPorts = exposedPorts,
            Labels = new Dictionary<string, string>
            {
                ["eh.managed"] = "true",
                ["eh.instance_id"] = shortId,
                ["eh.service"] = svc.Name
            },
            HostConfig = hostConfig,
            NetworkingConfig = new NetworkingConfig
            {
                EndpointsConfig = new Dictionary<string, EndpointSettings>
                {
                    [primaryNet] = new EndpointSettings { Aliases = aliases }
                }
            }
        };

        var created = await _client.Containers.CreateContainerAsync(createParams, ct);

        if (svc.NetworkTier.Equals("both", StringComparison.OrdinalIgnoreCase))
        {
            await _client.Networks.ConnectNetworkAsync(internalNetName, new NetworkConnectParameters
            {
                Container = created.ID,
                EndpointConfig = new EndpointSettings { Aliases = aliases }
            }, ct);
        }

        await _client.Containers.StartContainerAsync(created.ID, new ContainerStartParameters(), ct);
    }

    private async Task AttachCaddyToEdgeNetworkAsync(string edgeNetName, CancellationToken ct)
    {
        await _client.Networks.ConnectNetworkAsync(edgeNetName, new NetworkConnectParameters
        {
            Container = _dockerOpts.CaddyContainerName
        }, ct);
    }

    private async Task CleanupByShortIdAsync(string shortId, CancellationToken ct)
    {
        // 1. Disconnect eh-caddy from per-instance edge network first.
        var edgeNetName = $"eh-inst-{shortId}-edge";
        try
        {
            await _client.Networks.DisconnectNetworkAsync(edgeNetName, new NetworkDisconnectParameters
            {
                Container = _dockerOpts.CaddyContainerName,
                Force = true
            }, ct);
        }
        catch (Exception ex)
        {
            _logger.LogDebug(ex, "Caddy already disconnected from {Net}.", edgeNetName);
        }

        // 2. Remove all containers belonging to this instance.
        var containers = await _client.Containers.ListContainersAsync(new ContainersListParameters
        {
            All = true,
            Filters = new Dictionary<string, IDictionary<string, bool>>
            {
                ["label"] = new Dictionary<string, bool> { [$"eh.instance_id={shortId}"] = true }
            }
        }, ct);
        foreach (var c in containers)
        {
            try
            {
                await _client.Containers.RemoveContainerAsync(c.ID, new ContainerRemoveParameters { Force = true, RemoveVolumes = true }, ct);
            }
            catch (DockerApiException ex) when (ex.StatusCode is System.Net.HttpStatusCode.NotFound or System.Net.HttpStatusCode.Conflict)
            {
                _logger.LogDebug(ex, "Container {ContainerId} for lab {ShortId} already removed or removal in progress.", c.ID, shortId);
            }
        }

        // 3. Remove per-instance networks.
        var nets = await _client.Networks.ListNetworksAsync(new NetworksListParameters(), ct);
        foreach (var net in nets.Where(n => n.Labels is not null && n.Labels.TryGetValue("eh.instance_id", out var id) && id == shortId))
        {
            try { await _client.Networks.DeleteNetworkAsync(net.ID, ct); } catch { /* ignore */ }
        }

        // 4. Remove ephemeral flag volume.
        try
        {
            await _client.Volumes.RemoveAsync($"eh-flag-{shortId}", force: true, ct);
        }
        catch
        {
            // Ignore if volume wasn't created.
        }
    }

    public static HostConfig BuildServiceHostConfig(
        ServiceAllowlistSpec svc,
        string primaryNet,
        List<Mount> mounts,
        Dictionary<string, string> tmpfs) =>
        new()
        {
            NetworkMode = primaryNet,
            ReadonlyRootfs = svc.ReadOnlyRootfs,
            Privileged = false,
            CapDrop = ["ALL"],
            SecurityOpt = ["no-new-privileges:true"],
            // Allow non-root UID >= 1000 containers (e.g., mock IMDS on :80) to bind port 80 inside their own netns.
            Sysctls = new Dictionary<string, string>
            {
                ["net.ipv4.ip_unprivileged_port_start"] = "80"
            },
            Memory = svc.Resources.MemoryMb * 1024L * 1024L,
            NanoCPUs = (long)(svc.Resources.Cpu * 1_000_000_000L),
            PidsLimit = svc.Resources.PidsLimit,
            Mounts = mounts,
            Tmpfs = tmpfs
        };

    private string BuildHttpAccessUrl(string hostHeader) => _rangeOpts.ExposureMode switch
    {
        ExposureMode.NamedTunnel or ExposureMode.Vps => $"https://{hostHeader}",
        _ => $"http://{hostHeader}:{_rangeOpts.ProxyPort}"
    };

    private static List<ServiceAllowlistSpec> OrderServices(List<ServiceAllowlistSpec> services)
    {
        var remaining = new Dictionary<string, ServiceAllowlistSpec>(StringComparer.Ordinal);
        foreach (var s in services) remaining[s.Name] = s;
        var ordered = new List<ServiceAllowlistSpec>();

        while (remaining.Count > 0)
        {
            var ready = remaining.Values
                .Where(s => (s.DependsOn ?? []).All(dep => !remaining.ContainsKey(dep)))
                .ToList();
            if (ready.Count == 0)
            {
                ordered.AddRange(remaining.Values);
                break;
            }
            foreach (var r in ready)
            {
                ordered.Add(r);
                remaining.Remove(r.Name);
            }
        }
        return ordered;
    }

    public void Dispose() => _client.Dispose();
}
