using EthicalHacking.Core.Security;
using Xunit;

namespace EthicalHacking.Tests;

public sealed class ManifestSafetyValidatorTests
{
    private const string ValidDockerYaml = """
        id: demo-lab
        topic_id: 01-web-http
        title: Demo Lab
        pillar: web
        difficulty: easy
        points: 100
        tags: [http]
        authors: [{ name: Club }]
        summary: Minimal valid hardened docker manifest for unit testing.
        runtime:
          driver: docker
          ttl_minutes: 60
          entry_service: web
          entry_port: 8080
          protocol: http
          services:
            - name: web
              image: ghcr.io/eh/demo@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
              network_tier: edge
              read_only_rootfs: true
              user: "1000:1000"
              resources:
                cpu: 0.5
                memory_mb: 128
                pids_limit: 64
        flag:
          mode: dynamic_file
          flag_target_service: web
          pattern: "EH{...}"
        solution:
          writeup_path: solution/WRITEUP.md
          verify_script: solution/verify.py
        """;

    [Fact]
    public void Accepts_Hardened_DigestPinned_Docker_Manifest()
    {
        var manifest = ManifestSafetyValidator.ValidateChallengeYaml(ValidDockerYaml, requireDigestImages: true);
        Assert.Equal("demo-lab", manifest.Id);
    }

    [Theory]
    [InlineData("privileged: true")]
    [InlineData("cap_add:\n  - SYS_ADMIN")]
    [InlineData("network_mode: host")]
    [InlineData("pid: host")]
    [InlineData("ipc: host")]
    [InlineData("devices:\n  - /dev/sda:/dev/sda")]
    [InlineData("binds:\n  - /var/run/docker.sock:/var/run/docker.sock")]
    [InlineData("build: .")]
    public void Rejects_Forbidden_Escape_Primitives(string injectedSnippet)
    {
        var badYaml = ValidDockerYaml + "\n" + injectedSnippet;
        Assert.Throws<SafetyViolationException>(() =>
            ManifestSafetyValidator.ValidateChallengeYaml(badYaml, requireDigestImages: false));
    }

    [Fact]
    public void Rejects_Root_User_And_Env_Flag()
    {
        var badYaml = ValidDockerYaml
            .Replace("user: \"1000:1000\"", "user: \"0:0\"")
            .Replace("read_only_rootfs: true", "read_only_rootfs: true\n      env:\n        EH_FLAG: EH{bad}");

        var ex = Assert.Throws<SafetyViolationException>(() =>
            ManifestSafetyValidator.ValidateChallengeYaml(badYaml, requireDigestImages: false));

        Assert.Contains(ex.Violations, v => v.Contains("non-root", StringComparison.OrdinalIgnoreCase));
        Assert.Contains(ex.Violations, v => v.Contains("EH_FLAG", StringComparison.Ordinal));
    }

    [Fact]
    public void Rejects_Insecure_K3s_Manifests()
    {
        var badK3s = """
            apiVersion: apps/v1
            kind: Deployment
            metadata:
              name: bad
            spec:
              template:
                spec:
                  hostNetwork: true
                  volumes:
                    - name: host-root
                      hostPath:
                        path: /
                  containers:
                    - name: web
                      image: nginx:latest
                      ports:
                        - containerPort: 80
                          hostPort: 80
                      securityContext:
                        runAsUser: 0
                        allowPrivilegeEscalation: true
                      env:
                        - name: EH_FLAG
                          value: EH{nope}
            """;

        var violations = new List<string>();
        ManifestSafetyValidator.ValidateK3sManifestYaml(badK3s, requireDigestImages: true, violations);

        Assert.Contains(violations, v => v.Contains("hostNetwork", StringComparison.Ordinal));
        Assert.Contains(violations, v => v.Contains("hostPath", StringComparison.Ordinal));
        Assert.Contains(violations, v => v.Contains("hostPort", StringComparison.Ordinal));
        Assert.Contains(violations, v => v.Contains("runAsUser", StringComparison.Ordinal));
        Assert.Contains(violations, v => v.Contains("allowPrivilegeEscalation", StringComparison.Ordinal));
        Assert.Contains(violations, v => v.Contains("EH_FLAG", StringComparison.Ordinal));
    }
}
