using System.Text.RegularExpressions;
using EthicalHacking.Core.Manifests;
using YamlDotNet.Core;
using YamlDotNet.Core.Events;
using YamlDotNet.Serialization;

namespace EthicalHacking.Core.Security;

public sealed class SafetyViolationException : Exception
{
    public IReadOnlyList<string> Violations { get; }

    public SafetyViolationException(IEnumerable<string> violations)
        : base("Manifest failed allowlist security validation: " + string.Join("; ", violations))
    {
        Violations = violations.ToList();
    }
}

public static partial class ManifestSafetyValidator
{
    private static readonly HashSet<string> AllowedK8sKinds = new(StringComparer.Ordinal)
    {
        "Deployment", "Service", "ConfigMap", "Ingress", "NetworkPolicy", "Job"
    };

    private static readonly HashSet<string> ForbiddenDockerKeys = new(StringComparer.OrdinalIgnoreCase)
    {
        "privileged", "cap_add", "security_opt", "pid", "ipc", "network_mode",
        "devices", "volumes", "binds", "build", "extends", "extra_hosts"
    };

    private static readonly HashSet<string> ForbiddenCapAdd = new(StringComparer.OrdinalIgnoreCase)
    {
        "SYS_ADMIN", "SYS_PTRACE", "NET_ADMIN", "NET_RAW", "DAC_OVERRIDE", "ALL"
    };

    [GeneratedRegex(@"^([1-9][0-9]*):([1-9][0-9]*)$")]
    private static partial Regex NonRootUidGidRegex();

    [GeneratedRegex(@"@sha256:[a-f0-9]{64}$")]
    private static partial Regex DigestPinnedImageRegex();

    public static ChallengeManifest ValidateChallengeYaml(
        string rawYaml,
        bool requireDigestImages = false,
        IEnumerable<string>? k3sManifestFiles = null)
    {
        var violations = new List<string>();
        CheckRawYamlForForbiddenKeys(rawYaml, violations);

        ChallengeManifest manifest;
        try
        {
            manifest = ChallengeManifest.DeserializeStrict(rawYaml);
        }
        catch (YamlException ex)
        {
            violations.Add($"Strict allowlist deserialization rejected unapproved or malformed key: {ex.Message}");
            throw new SafetyViolationException(violations);
        }

        if (manifest.Runtime.Driver.Equals("docker", StringComparison.OrdinalIgnoreCase))
        {
            ValidateDockerRuntime(manifest, requireDigestImages, violations);
        }
        else if (manifest.Runtime.Driver.Equals("k3s", StringComparison.OrdinalIgnoreCase))
        {
            if (k3sManifestFiles is not null)
            {
                foreach (var k8sYaml in k3sManifestFiles)
                {
                    ValidateK3sManifestYaml(k8sYaml, requireDigestImages, violations);
                }
            }
        }
        else
        {
            violations.Add($"Unsupported runtime driver '{manifest.Runtime.Driver}'.");
        }

        if (violations.Count > 0)
        {
            throw new SafetyViolationException(violations);
        }

        return manifest;
    }

    public static void ValidateK3sManifestYaml(string yamlContent, bool requireDigestImages, List<string> violations)
    {
        var deserializer = new DeserializerBuilder().Build();
        var parser = new Parser(new StringReader(yamlContent));
        if (!parser.TryConsume<StreamStart>(out _))
        {
            return;
        }
        while (parser.Accept<DocumentStart>(out _))
        {
            var obj = deserializer.Deserialize<object?>(parser);
            if (obj is null)
            {
                continue;
            }
            if (obj is not Dictionary<object, object> doc)
            {
                violations.Add("K8s manifest document must be a YAML mapping.");
                continue;
            }

            var kind = GetString(doc, "kind");
            if (string.IsNullOrEmpty(kind) || !AllowedK8sKinds.Contains(kind))
            {
                violations.Add($"K8s Kind '{kind}' is not allowlisted.");
                continue;
            }

            if (kind is "Deployment" or "Job")
            {
                var podSpec = GetDict(GetDict(GetDict(doc, "spec"), "template"), "spec");
                if (podSpec is null)
                {
                    violations.Add($"{kind} missing spec.template.spec.");
                    continue;
                }

                foreach (var hostFlag in new[] { "hostNetwork", "hostPID", "hostIPC" })
                {
                    if (GetBool(podSpec, hostFlag) == true)
                    {
                        violations.Add($"{kind}: {hostFlag}=true is forbidden.");
                    }
                }

                if (GetList(podSpec, "volumes") is { } volumes)
                {
                    foreach (var v in volumes.OfType<Dictionary<object, object>>())
                    {
                        if (v.ContainsKey("hostPath"))
                        {
                            violations.Add($"{kind}: hostPath volume mount is forbidden.");
                        }
                    }
                }

                ValidateK8sContainers(GetList(podSpec, "containers"), kind, requireDigestImages, violations);
                ValidateK8sContainers(GetList(podSpec, "initContainers"), $"{kind}-init", requireDigestImages, violations);
            }
        }
    }

    private static void ValidateDockerRuntime(
        ChallengeManifest manifest,
        bool requireDigestImages,
        List<string> violations)
    {
        if (manifest.Runtime.Services.Count == 0)
        {
            violations.Add("Docker runtime requires at least one service.");
            return;
        }

        var names = new HashSet<string>(StringComparer.Ordinal);
        foreach (var svc in manifest.Runtime.Services)
        {
            names.Add(svc.Name);

            if (!NonRootUidGidRegex().IsMatch(svc.User))
            {
                violations.Add($"Service '{svc.Name}' must specify non-root uid:gid >= 1000 (got '{svc.User}').");
            }

            if (requireDigestImages && !DigestPinnedImageRegex().IsMatch(svc.Image))
            {
                violations.Add($"Production mode requires digest-pinned image (@sha256:...) for '{svc.Name}'.");
            }

            if (svc.Env is not null && svc.Env.ContainsKey("EH_FLAG"))
            {
                violations.Add($"Service '{svc.Name}' cannot define EH_FLAG in runtime env; use dynamic_file or datastore_init.");
            }

            if (svc.Resources.Cpu is <= 0 or > 4.0)
            {
                violations.Add($"Service '{svc.Name}' CPU limit must be within (0, 4.0].");
            }

            if (svc.Resources.MemoryMb is < 32 or > 2048)
            {
                violations.Add($"Service '{svc.Name}' memory_mb must be within [32, 2048].");
            }

            if (svc.Resources.PidsLimit is < 16 or > 512)
            {
                violations.Add($"Service '{svc.Name}' pids_limit must be within [16, 512].");
            }
        }

        if (!names.Contains(manifest.Runtime.EntryService))
        {
            violations.Add($"entry_service '{manifest.Runtime.EntryService}' not defined in services.");
        }

        if (manifest.Flag.Mode.Equals("dynamic_file", StringComparison.OrdinalIgnoreCase))
        {
            if (string.IsNullOrWhiteSpace(manifest.Flag.FlagTargetService) || !names.Contains(manifest.Flag.FlagTargetService))
            {
                violations.Add("flag.mode=dynamic_file requires valid flag_target_service.");
            }
        }
        else if (manifest.Flag.Mode.Equals("datastore_init", StringComparison.OrdinalIgnoreCase))
        {
            if (!manifest.Runtime.InitSteps.Any(i => i.ReceivesFlag))
            {
                violations.Add("flag.mode=datastore_init requires an init_step with receives_flag: true.");
            }
        }
    }

    private static void ValidateK8sContainers(
        List<object>? containers,
        string ownerKind,
        bool requireDigestImages,
        List<string> violations)
    {
        if (containers is null) return;

        foreach (var c in containers.OfType<Dictionary<object, object>>())
        {
            var cname = GetString(c, "name") ?? "<unnamed>";
            var image = GetString(c, "image") ?? string.Empty;
            if (requireDigestImages && !DigestPinnedImageRegex().IsMatch(image))
            {
                violations.Add($"{ownerKind}/{cname}: production mode requires digest-pinned image.");
            }

            var sc = GetDict(c, "securityContext");
            if (sc is null)
            {
                violations.Add($"{ownerKind}/{cname}: missing securityContext.");
                continue;
            }

            if (GetBool(sc, "privileged") == true)
            {
                violations.Add($"{ownerKind}/{cname}: privileged=true is forbidden.");
            }
            if (GetBool(sc, "allowPrivilegeEscalation") != false)
            {
                violations.Add($"{ownerKind}/{cname}: allowPrivilegeEscalation must be false.");
            }
            if (GetBool(sc, "runAsNonRoot") != true)
            {
                violations.Add($"{ownerKind}/{cname}: runAsNonRoot must be true.");
            }
            var runAsUser = GetInt(sc, "runAsUser");
            if (runAsUser is null or < 1000)
            {
                violations.Add($"{ownerKind}/{cname}: runAsUser must be >= 1000.");
            }

            var caps = GetDict(sc, "capabilities");
            var drop = GetList(caps, "drop")?.Select(x => x?.ToString() ?? "").ToHashSet(StringComparer.OrdinalIgnoreCase) ?? [];
            if (!drop.Contains("ALL"))
            {
                violations.Add($"{ownerKind}/{cname}: capabilities.drop must include ALL.");
            }
            var add = GetList(caps, "add")?.Select(x => x?.ToString() ?? "") ?? [];
            foreach (var cap in add)
            {
                if (ForbiddenCapAdd.Contains(cap))
                {
                    violations.Add($"{ownerKind}/{cname}: forbidden capability '{cap}'.");
                }
            }

            if (GetList(c, "ports") is { } ports)
            {
                foreach (var p in ports.OfType<Dictionary<object, object>>())
                {
                    if (p.ContainsKey("hostPort"))
                    {
                        violations.Add($"{ownerKind}/{cname}: hostPort is forbidden.");
                    }
                }
            }

            var limits = GetDict(GetDict(c, "resources"), "limits");
            if (limits is null)
            {
                violations.Add($"{ownerKind}/{cname}: resources.limits must be defined.");
            }

            if (GetList(c, "env") is { } envList)
            {
                foreach (var env in envList.OfType<Dictionary<object, object>>())
                {
                    if (string.Equals(GetString(env, "name"), "EH_FLAG", StringComparison.Ordinal))
                    {
                        violations.Add($"{ownerKind}/{cname}: EH_FLAG cannot be passed as Pod env var.");
                    }
                }
            }
        }
    }

    private static void CheckRawYamlForForbiddenKeys(string rawYaml, List<string> violations)
    {
        var deserializer = new DeserializerBuilder().Build();
        object? root;
        try
        {
            root = deserializer.Deserialize<object?>(rawYaml);
        }
        catch
        {
            return;
        }

        void Walk(object? node)
        {
            switch (node)
            {
                case Dictionary<object, object> dict:
                    foreach (var kv in dict)
                    {
                        var key = kv.Key?.ToString() ?? string.Empty;
                        if (ForbiddenDockerKeys.Contains(key))
                        {
                            violations.Add($"Forbidden runtime property '{key}' detected in manifest.");
                        }
                        Walk(kv.Value);
                    }
                    break;
                case List<object> list:
                    foreach (var item in list) Walk(item);
                    break;
            }
        }

        Walk(root);
    }

    private static Dictionary<object, object>? GetDict(Dictionary<object, object>? d, string key) =>
        d is not null && d.TryGetValue(key, out var val) ? val as Dictionary<object, object> : null;

    private static List<object>? GetList(Dictionary<object, object>? d, string key) =>
        d is not null && d.TryGetValue(key, out var val) ? val as List<object> : null;

    private static string? GetString(Dictionary<object, object>? d, string key) =>
        d is not null && d.TryGetValue(key, out var val) ? val?.ToString() : null;

    private static bool? GetBool(Dictionary<object, object>? d, string key)
    {
        if (d is null || !d.TryGetValue(key, out var val) || val is null) return null;
        return val is bool b ? b : bool.TryParse(val.ToString(), out var parsed) ? parsed : null;
    }

    private static int? GetInt(Dictionary<object, object>? d, string key)
    {
        if (d is null || !d.TryGetValue(key, out var val) || val is null) return null;
        return int.TryParse(val.ToString(), out var parsed) ? parsed : null;
    }
}
