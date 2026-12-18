namespace EthicalHacking.Core.Entities;

public enum Pillar
{
    Web,
    Cloud,
    Net
}

public enum Difficulty
{
    Easy,
    Medium,
    Hard,
    Insane
}

public enum RuntimeDriverType
{
    Docker,
    K3s
}

public enum FlagMode
{
    DynamicFile,
    DatastoreInit,
    StaticHash
}

public enum InstanceStatus
{
    Starting,
    Running,
    Stopping,
    Expired,
    Error
}

public enum UserRole
{
    Member,
    Author,
    Admin
}

public enum ExposureMode
{
    Localhost,
    NamedTunnel,
    QuickTunnelFallback,
    Vps
}
