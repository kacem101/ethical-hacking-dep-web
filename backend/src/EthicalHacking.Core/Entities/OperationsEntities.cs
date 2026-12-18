namespace EthicalHacking.Core.Entities;

public sealed class LabInstance
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public required string ShortId { get; set; }
    public Guid UserId { get; set; }
    public required string ChallengeId { get; set; }
    public RuntimeDriverType Driver { get; set; }
    public string Protocol { get; set; } = "http";
    public string RuntimeRef { get; set; } = string.Empty;
    public string AccessUrl { get; set; } = string.Empty;
    public string HostHeader { get; set; } = string.Empty;
    public string UpstreamTarget { get; set; } = string.Empty;
    public string? FlagSecretToken { get; set; }
    public InstanceStatus Status { get; set; } = InstanceStatus.Starting;
    public string? ErrorDetail { get; set; }
    public DateTimeOffset CreatedAtUtc { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset ExpiresAtUtc { get; set; }
    public DateTimeOffset? StoppedAtUtc { get; set; }
}

public sealed class PortLease
{
    public int Id { get; set; }
    public int SubnetSlot { get; set; }
    public int HostPort { get; set; }
    public Guid InstanceId { get; set; }
    public DateTimeOffset AllocatedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class RouteRecord
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public required string RouteId { get; set; }
    public Guid InstanceId { get; set; }
    public required string HostHeader { get; set; }
    public required string UpstreamDial { get; set; }
    public bool PreserveHost { get; set; } = true;
    public DateTimeOffset UpdatedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class Submission
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid UserId { get; set; }
    public required string ChallengeId { get; set; }
    public required string SubmittedFlagHash { get; set; }
    public bool IsCorrect { get; set; }
    public bool IsGuided { get; set; }
    public string SolveMode { get; set; } = "independent";
    public int PointsAwarded { get; set; }
    public DateTimeOffset SubmittedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class WriteupReveal
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid UserId { get; set; }
    public required string ChallengeId { get; set; }
    public DateTimeOffset RevealedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class DocProgress
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid UserId { get; set; }
    public required string DocModuleId { get; set; }
    public DateTimeOffset CompletedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class HintUnlock
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid UserId { get; set; }
    public required string ChallengeId { get; set; }
    public required string HintId { get; set; }
    public int CostPoints { get; set; }
    public DateTimeOffset UnlockedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class ChallengeGuideActivation
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid UserId { get; set; }
    public required string ChallengeId { get; set; }
    public int UnlockedSteps { get; set; } = 1;
    public DateTimeOffset ActivatedAtUtc { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset UpdatedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class StudyNote
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid UserId { get; set; }
    public required string AuthorUsername { get; set; }
    public required string ChallengeId { get; set; }
    public required string Title { get; set; }
    public required string MarkdownBody { get; set; }
    public DateTimeOffset CreatedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class AuditEvent
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid? ActorUserId { get; set; }
    public required string Action { get; set; }
    public required string Target { get; set; }
    public string MetadataJson { get; set; } = "{}";
    public DateTimeOffset TimestampUtc { get; set; } = DateTimeOffset.UtcNow;
}
