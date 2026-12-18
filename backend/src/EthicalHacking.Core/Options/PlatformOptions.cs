using EthicalHacking.Core.Entities;

namespace EthicalHacking.Core.Options;

public sealed class RangeOptions
{
    public const string SectionName = "Range";

    public ExposureMode ExposureMode { get; set; } = ExposureMode.Localhost;
    public string LabDomain { get; set; } = "localhost";
    public int ProxyPort { get; set; } = 8080;
    public string? PublicBaseUrl { get; set; }
    public int PortPoolStart { get; set; } = 20000;
    public int PortPoolEnd { get; set; } = 20500;
    public int MaxActiveInstancesPerUser { get; set; } = 2;
    public int MaxTotalActiveLabs { get; set; } = 25;
    public string LabCidrBase { get; set; } = "10.200.0.0/16";
    public int DefaultTtlMinutes { get; set; } = 60;
    public bool AllowLocalBuild { get; set; } = true;
    public string FlagHmacSecret { get; set; } = "dev_only_replace_with_random_hmac_secret";
    public string ContentRoot { get; set; } = "/app/content";
}

public sealed class DatabaseOptions
{
    public const string SectionName = "Database";
    public string ConnectionString { get; set; } = string.Empty;
}

public sealed class JwtOptions
{
    public const string SectionName = "Jwt";
    public string SigningKey { get; set; } = "dev_only_replace_with_at_least_32_bytes_random_secret_key";
    public string Issuer { get; set; } = "ethical-hacking-range";
    public string Audience { get; set; } = "ethical-hacking-clients";
    public int AccessTokenHours { get; set; } = 24;
}

public sealed class DockerOptions
{
    public const string SectionName = "Docker";
    public string Endpoint { get; set; } = "tcp://eh-docker-proxy:2375";
    public string CaddyContainerName { get; set; } = "eh-caddy";
    public string FlagInitImage { get; set; } = "eh-flag-init:local";
    public string TcpEdgeNetworkName { get; set; } = "eh-edge-tcp";
}

public sealed class CaddyOptions
{
    public const string SectionName = "Caddy";
    public string AdminEndpoint { get; set; } = "unix:///run/caddy/caddy.sock";
    public string ServerName { get; set; } = "labs";
}

public sealed class K8sOptions
{
    public const string SectionName = "K8s";
    public bool Enabled { get; set; }
    public string KubeConfigPath { get; set; } = "/run/kube/config";
    public string Context { get; set; } = "k3d-eh-range";
    public string IngressUpstream { get; set; } = "k3d-eh-range-server-0:80";
    public string BaseManifestsPath { get; set; } = "/app/deploy/k3s/base";
    public string NamespacePrefix { get; set; } = "eh-inst-";
}

public sealed class TunnelOptions
{
    public const string SectionName = "Tunnel";
    public string? CloudflareTunnelToken { get; set; }
    public bool EnableQuickTunnelFallback { get; set; }
}
