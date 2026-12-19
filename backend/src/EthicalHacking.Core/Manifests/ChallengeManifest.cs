using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace EthicalHacking.Core.Manifests;

public sealed class TopicManifest
{
    public string Id { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public int Order { get; set; }
    public string Pillar { get; set; } = "web";
    public string Summary { get; set; } = string.Empty;
    public List<string> Prerequisites { get; set; } = [];
    public List<string> SkillTags { get; set; } = [];
    public List<string> LearningObjectives { get; set; } = [];
    public List<string> Maintainers { get; set; } = [];
}

public sealed class ChallengeManifest
{
    public string Id { get; set; } = string.Empty;
    public string TopicId { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Pillar { get; set; } = "web";
    public string Difficulty { get; set; } = "easy";
    public int Points { get; set; }
    public List<string> Tags { get; set; } = [];
    public List<AuthorManifest> Authors { get; set; } = [];
    public string Summary { get; set; } = string.Empty;
    public List<string> LearningOutcomes { get; set; } = [];
    public List<HintManifest> Hints { get; set; } = [];
    public List<GuidedStepManifest> GuidedSteps { get; set; } = [];
    public RuntimeManifest Runtime { get; set; } = new();
    public FlagManifest Flag { get; set; } = new();
    public SolutionManifest Solution { get; set; } = new();

    public static ChallengeManifest DeserializeStrict(string yaml)
    {
        var deserializer = new DeserializerBuilder()
            .WithNamingConvention(UnderscoredNamingConvention.Instance)
            .Build();
        return deserializer.Deserialize<ChallengeManifest>(yaml)
            ?? throw new InvalidOperationException("Challenge manifest YAML deserialized to null.");
    }
}

public sealed class AuthorManifest
{
    public string Name { get; set; } = string.Empty;
    public string? Github { get; set; }
}

public sealed class HintManifest
{
    public string Id { get; set; } = string.Empty;
    public int CostPoints { get; set; }
    public string Text { get; set; } = string.Empty;
}

public sealed class GuidedStepManifest
{
    public string Id { get; set; } = string.Empty;
    public string Phase { get; set; } = "recon";
    public string Title { get; set; } = string.Empty;
    public string Prompt { get; set; } = string.Empty;
    public List<string> SearchKeywords { get; set; } = [];
    public string CheckpointQuestion { get; set; } = string.Empty;
}

public sealed class RuntimeManifest
{
    public string Driver { get; set; } = "docker";
    public int TtlMinutes { get; set; } = 60;
    public string EntryService { get; set; } = string.Empty;
    public int EntryPort { get; set; } = 8080;
    public string Protocol { get; set; } = "http";
    public List<ServiceAllowlistSpec> Services { get; set; } = [];
    public List<InitStepSpec> InitSteps { get; set; } = [];
    public string? K3sManifestsDir { get; set; }
}

public sealed class ServiceAllowlistSpec
{
    public string Name { get; set; } = string.Empty;
    public string Image { get; set; } = string.Empty;
    public string? DevDockerfile { get; set; }
    public List<string>? Command { get; set; }
    public Dictionary<string, string>? Env { get; set; }
    public string NetworkTier { get; set; } = "edge";
    public List<string>? NetworkAliases { get; set; }
    public List<string>? DependsOn { get; set; }
    public bool ReadOnlyRootfs { get; set; } = true;
    public List<string>? WritableTmpfs { get; set; }
    public string User { get; set; } = "1000:1000";
    public ResourceLimitsSpec Resources { get; set; } = new();
    public string? HealthcheckPath { get; set; }
}

public sealed class InitStepSpec
{
    public string Name { get; set; } = string.Empty;
    public string Image { get; set; } = string.Empty;
    public string? DevDockerfile { get; set; }
    public List<string>? Command { get; set; }
    public Dictionary<string, string>? Env { get; set; }
    public string NetworkTier { get; set; } = "internal";
    public bool ReceivesFlag { get; set; }
    public List<string>? DependsOn { get; set; }
}

public sealed class ResourceLimitsSpec
{
    public double Cpu { get; set; } = 0.5;
    public int MemoryMb { get; set; } = 128;
    public int PidsLimit { get; set; } = 64;
}

public sealed class FlagManifest
{
    public string Mode { get; set; } = "dynamic_file";
    public string? FlagTargetService { get; set; }
    public string? StaticSha256 { get; set; }
    public string Pattern { get; set; } = "EH{...}";
}

public sealed class SolutionManifest
{
    public string WriteupPath { get; set; } = "solution/WRITEUP.md";
    public string VerifyScript { get; set; } = "solution/verify.py";
}
