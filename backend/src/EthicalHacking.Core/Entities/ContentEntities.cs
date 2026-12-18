namespace EthicalHacking.Core.Entities;

public sealed class User
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public required string Username { get; set; }
    public required string Email { get; set; }
    public required string PasswordHash { get; set; }
    public string? GitHubHandle { get; set; }
    public UserRole Role { get; set; } = UserRole.Member;
    public DateTimeOffset CreatedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class Topic
{
    public string Id { get; set; } = string.Empty;
    public required string Title { get; set; }
    public int Order { get; set; }
    public Pillar Pillar { get; set; }
    public required string Summary { get; set; }
    public string PrerequisitesJson { get; set; } = "[]";
    public string SkillTagsJson { get; set; } = "[]";
    public string LearningObjectivesJson { get; set; } = "[]";
    public string MaintainersJson { get; set; } = "[]";
    public DateTimeOffset UpdatedAtUtc { get; set; } = DateTimeOffset.UtcNow;

    public List<DocModule> Docs { get; set; } = [];
    public List<Challenge> Challenges { get; set; } = [];
}

public sealed class DocModule
{
    public string Id { get; set; } = string.Empty;
    public required string TopicId { get; set; }
    public required string Slug { get; set; }
    public required string Title { get; set; }
    public int Order { get; set; }
    public int ReadTimeMinutes { get; set; }
    public string Difficulty { get; set; } = "beginner";
    public string AuthorsJson { get; set; } = "[]";
    public required string MarkdownBody { get; set; }
    public required string FilePath { get; set; }
}

public sealed class Challenge
{
    public string Id { get; set; } = string.Empty;
    public required string TopicId { get; set; }
    public required string Title { get; set; }
    public Pillar Pillar { get; set; }
    public Difficulty Difficulty { get; set; }
    public int Points { get; set; }
    public string TagsJson { get; set; } = "[]";
    public string AuthorsJson { get; set; } = "[]";
    public required string Summary { get; set; }
    public string LearningOutcomesJson { get; set; } = "[]";
    public string HintsJson { get; set; } = "[]";
    public string GuidedStepsJson { get; set; } = "[]";
    public RuntimeDriverType Driver { get; set; }
    public string Protocol { get; set; } = "http";
    public int TtlMinutes { get; set; } = 60;
    public FlagMode FlagMode { get; set; }
    public string? StaticFlagSha256 { get; set; }
    public required string ManifestYaml { get; set; }
    public required string ContentDir { get; set; }
    public required string WriteupMarkdown { get; set; }
    public required string VerifyScriptPath { get; set; }
    public DateTimeOffset UpdatedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}
