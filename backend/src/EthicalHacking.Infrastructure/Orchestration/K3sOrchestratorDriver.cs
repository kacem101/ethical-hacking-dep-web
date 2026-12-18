using System.Runtime.CompilerServices;
using System.Text;
using EthicalHacking.Core.Entities;
using EthicalHacking.Core.Interfaces;
using EthicalHacking.Core.Manifests;
using EthicalHacking.Core.Options;
using k8s;
using k8s.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace EthicalHacking.Infrastructure.Orchestration;

public sealed class K3sOrchestratorDriver(
    IOptions<K8sOptions> k8sOptions,
    IOptions<RangeOptions> rangeOptions,
    ILogger<K3sOrchestratorDriver> logger) : IOrchestratorDriver
{
    private readonly K8sOptions _k8sOpts = k8sOptions.Value;
    private readonly RangeOptions _rangeOpts = rangeOptions.Value;

    public RuntimeDriverType DriverType => RuntimeDriverType.K3s;

    public async Task<LaunchResult> StartAsync(
        LabInstance instance,
        Challenge challenge,
        ChallengeManifest manifest,
        PortLease lease,
        string? dynamicFlag,
        CancellationToken ct)
    {
        if (!_k8sOpts.Enabled)
        {
            throw new InvalidOperationException("K3s runtime is disabled (K8s:Enabled=false). Run setup-local script with k3d enabled.");
        }

        using var client = CreateClient();
        var ns = $"{_k8sOpts.NamespacePrefix}{instance.ShortId}";
        var hostHeader = $"{instance.ShortId}.labs.{_rangeOpts.LabDomain}";

        try
        {
            // 1. Create ephemeral isolated namespace.
            await client.CoreV1.CreateNamespaceAsync(new V1Namespace
            {
                Metadata = new V1ObjectMeta
                {
                    Name = ns,
                    Labels = new Dictionary<string, string>
                    {
                        ["eh.managed"] = "true",
                        ["eh.instance_id"] = instance.ShortId
                    }
                }
            }, cancellationToken: ct);

            // 2. Apply baseline ResourceQuota, LimitRange, and default-deny cross-namespace NetworkPolicy.
            await ApplyBasePoliciesAsync(client, ns, ct);

            // 3. Inject dynamic flag as Secret mounted read-only ONLY on flag_target_service pod.
            if (!string.IsNullOrEmpty(dynamicFlag))
            {
                await client.CoreV1.CreateNamespacedSecretAsync(new V1Secret
                {
                    Metadata = new V1ObjectMeta { Name = "eh-flag", NamespaceProperty = ns },
                    StringData = new Dictionary<string, string> { ["eh_flag"] = dynamicFlag }
                }, ns, cancellationToken: ct);
            }

            // 4. Deploy challenge's validated manifests.
            var k3sDir = Path.Combine(challenge.ContentDir, manifest.Runtime.K3sManifestsDir ?? "k3s");
            foreach (var file in Directory.GetFiles(k3sDir, "*.y*ml").OrderBy(x => x, StringComparer.Ordinal))
            {
                var yaml = (await File.ReadAllTextAsync(file, ct)).Replace("__LAB_HOST__", hostHeader, StringComparison.Ordinal);
                var objects = KubernetesYaml.LoadAllFromString(yaml);
                foreach (var obj in objects)
                {
                    await ApplyObjectAsync(client, ns, obj, ct);
                }
            }

            var accessUrl = _rangeOpts.ExposureMode is ExposureMode.NamedTunnel or ExposureMode.Vps
                ? $"https://{hostHeader}"
                : $"http://{hostHeader}:{_rangeOpts.ProxyPort}";

            return new LaunchResult($"k3s:{ns}", _k8sOpts.IngressUpstream, hostHeader, accessUrl);
        }
        catch
        {
            await CleanupNamespaceAsync(ns, CancellationToken.None);
            throw;
        }
    }

    public Task StopAsync(LabInstance instance, CancellationToken ct) =>
        CleanupNamespaceAsync($"{_k8sOpts.NamespacePrefix}{instance.ShortId}", ct);

    public async Task<string> GetRuntimeStatusAsync(LabInstance instance, CancellationToken ct)
    {
        if (!_k8sOpts.Enabled) return "disabled";
        using var client = CreateClient();
        var ns = $"{_k8sOpts.NamespacePrefix}{instance.ShortId}";
        var pods = await client.CoreV1.ListNamespacedPodAsync(ns, cancellationToken: ct);
        if (pods.Items.Count == 0) return "pending";
        return pods.Items.All(p => p.Status?.Phase == "Running")
            ? "running"
            : string.Join(",", pods.Items.Select(p => $"{p.Metadata.Name}:{p.Status?.Phase}"));
    }

    public async IAsyncEnumerable<string> StreamLogsAsync(LabInstance instance, [EnumeratorCancellation] CancellationToken ct)
    {
        if (!_k8sOpts.Enabled) yield break;
        using var client = CreateClient();
        var ns = $"{_k8sOpts.NamespacePrefix}{instance.ShortId}";
        var pods = await client.CoreV1.ListNamespacedPodAsync(ns, cancellationToken: ct);
        foreach (var pod in pods.Items)
        {
            await using var stream = await client.CoreV1.ReadNamespacedPodLogAsync(pod.Metadata.Name, ns, tailLines: 100, cancellationToken: ct);
            using var reader = new StreamReader(stream, Encoding.UTF8);
            while (await reader.ReadLineAsync(ct) is { } line)
            {
                yield return $"[{pod.Metadata.Name}] {line}";
            }
        }
    }

    public async Task<IReadOnlyList<string>> ListManagedRefsAsync(CancellationToken ct)
    {
        if (!_k8sOpts.Enabled) return [];
        using var client = CreateClient();
        var list = await client.CoreV1.ListNamespaceAsync(labelSelector: "eh.managed=true", cancellationToken: ct);
        return list.Items.Select(n => $"k3s:{n.Metadata.Name}").ToList();
    }

    public Task CleanupOrphanRefAsync(string runtimeRef, CancellationToken ct)
    {
        var ns = runtimeRef.StartsWith("k3s:", StringComparison.Ordinal) ? runtimeRef["k3s:".Length..] : runtimeRef;
        return CleanupNamespaceAsync(ns, ct);
    }

    private Kubernetes CreateClient()
    {
        var config = File.Exists(_k8sOpts.KubeConfigPath)
            ? KubernetesClientConfiguration.BuildConfigFromConfigFile(_k8sOpts.KubeConfigPath, _k8sOpts.Context)
            : KubernetesClientConfiguration.BuildDefaultConfig();
        return new Kubernetes(config);
    }

    private async Task ApplyBasePoliciesAsync(Kubernetes client, string ns, CancellationToken ct)
    {
        if (!Directory.Exists(_k8sOpts.BaseManifestsPath)) return;

        foreach (var file in Directory.GetFiles(_k8sOpts.BaseManifestsPath, "*.y*ml").OrderBy(x => x, StringComparer.Ordinal))
        {
            var objects = KubernetesYaml.LoadAllFromFileAsync(file);
            foreach (var obj in await objects)
            {
                await ApplyObjectAsync(client, ns, obj, ct);
            }
        }
    }

    private static async Task ApplyObjectAsync(Kubernetes client, string ns, object obj, CancellationToken ct)
    {
        switch (obj)
        {
            case V1ResourceQuota quota:
                await client.CoreV1.CreateNamespacedResourceQuotaAsync(quota, ns, cancellationToken: ct);
                break;
            case V1LimitRange limit:
                await client.CoreV1.CreateNamespacedLimitRangeAsync(limit, ns, cancellationToken: ct);
                break;
            case V1NetworkPolicy np:
                await client.NetworkingV1.CreateNamespacedNetworkPolicyAsync(np, ns, cancellationToken: ct);
                break;
            case V1ConfigMap cm:
                await client.CoreV1.CreateNamespacedConfigMapAsync(cm, ns, cancellationToken: ct);
                break;
            case V1Deployment dep:
                await client.AppsV1.CreateNamespacedDeploymentAsync(dep, ns, cancellationToken: ct);
                break;
            case V1Service svc:
                await client.CoreV1.CreateNamespacedServiceAsync(svc, ns, cancellationToken: ct);
                break;
            case V1Ingress ing:
                await client.NetworkingV1.CreateNamespacedIngressAsync(ing, ns, cancellationToken: ct);
                break;
            case V1Job job:
                await client.BatchV1.CreateNamespacedJobAsync(job, ns, cancellationToken: ct);
                break;
        }
    }

    private async Task CleanupNamespaceAsync(string ns, CancellationToken ct)
    {
        if (!_k8sOpts.Enabled) return;
        try
        {
            using var client = CreateClient();
            await client.CoreV1.DeleteNamespaceAsync(ns, cancellationToken: ct);
        }
        catch (Exception ex)
        {
            logger.LogDebug(ex, "Namespace {Ns} delete completed/ignored.", ns);
        }
    }
}
