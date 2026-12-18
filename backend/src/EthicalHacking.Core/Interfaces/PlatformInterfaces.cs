using EthicalHacking.Core.Entities;
using EthicalHacking.Core.Manifests;

namespace EthicalHacking.Core.Interfaces;

public sealed record LaunchResult(
    string RuntimeRef,
    string UpstreamTarget,
    string HostHeader,
    string AccessUrl);

public sealed record RouteTarget(
    string RouteId,
    string HostHeader,
    string UpstreamDial,
    bool PreserveHost = true);

public sealed record InstanceEventMessage(
    string Type,
    string Message,
    string? Status,
    DateTimeOffset TimestampUtc);

public sealed record TunnelStatus(
    string Key,
    string Mode,
    bool IsRunning,
    string? PublicUrl,
    string TargetUrl,
    int? ProcessId);

public interface IOrchestratorDriver
{
    RuntimeDriverType DriverType { get; }
    Task<LaunchResult> StartAsync(
        LabInstance instance,
        Challenge challenge,
        ChallengeManifest manifest,
        PortLease lease,
        string? dynamicFlag,
        CancellationToken ct);

    Task StopAsync(LabInstance instance, CancellationToken ct);
    Task<string> GetRuntimeStatusAsync(LabInstance instance, CancellationToken ct);
    IAsyncEnumerable<string> StreamLogsAsync(LabInstance instance, CancellationToken ct);
    Task<IReadOnlyList<string>> ListManagedRefsAsync(CancellationToken ct);
    Task CleanupOrphanRefAsync(string runtimeRef, CancellationToken ct);
}

public interface IRouteManager
{
    Task<bool> IsHealthyAsync(CancellationToken ct);
    Task ReconcileRoutesAsync(IReadOnlyCollection<RouteTarget> desiredRoutes, CancellationToken ct);
}

public interface ITunnelManager
{
    Task<TunnelStatus> GetStatusAsync(CancellationToken ct);
    Task<TunnelStatus> StartQuickFallbackAsync(string targetUrl, CancellationToken ct);
    Task StopQuickFallbackAsync(CancellationToken ct);
}

public interface IFlagService
{
    string GenerateInstanceFlag(Guid userId, string challengeId, Guid instanceId);
    string HashFlag(string flag);
    bool VerifyFlag(Challenge challenge, LabInstance? activeInstance, string submittedFlag);
}

public interface IContentSyncService
{
    Task<ContentSyncReport> SyncFromDiskAsync(CancellationToken ct);
}

public sealed record ContentSyncReport(int TopicsSynced, int DocsSynced, int ChallengesSynced, IReadOnlyList<string> Warnings);

public interface ISubnetPortAllocator
{
    Task<PortLease> AllocateAsync(Guid instanceId, CancellationToken ct);
    Task ReleaseAsync(Guid instanceId, CancellationToken ct);
}

public interface IInstanceEventBus
{
    void Publish(Guid instanceId, InstanceEventMessage evt);
    IAsyncEnumerable<InstanceEventMessage> SubscribeAsync(Guid instanceId, CancellationToken ct);
}
