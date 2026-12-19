using System.Text.Json;
using EthicalHacking.Core.Entities;
using EthicalHacking.Core.Interfaces;
using EthicalHacking.Core.Manifests;
using EthicalHacking.Core.Options;
using EthicalHacking.Core.Security;
using EthicalHacking.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace EthicalHacking.Infrastructure.Content;

public sealed class ContentSyncService(
    RangeDbContext db,
    IOptions<RangeOptions> rangeOptions,
    ILogger<ContentSyncService> logger) : IContentSyncService
{
    private readonly RangeOptions _opts = rangeOptions.Value;

    public async Task<ContentSyncReport> SyncFromDiskAsync(CancellationToken ct)
    {
        var topicsRoot = Path.Combine(_opts.ContentRoot, "topics");
        var warnings = new List<string>();
        if (!Directory.Exists(topicsRoot))
        {
            warnings.Add($"Content topics directory not found: {topicsRoot}");
            return new ContentSyncReport(0, 0, 0, warnings);
        }

        var deserializer = new DeserializerBuilder()
            .WithNamingConvention(UnderscoredNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build();

        var topicsSynced = 0;
        var docsSynced = 0;
        var challengesSynced = 0;

        foreach (var topicDir in Directory.GetDirectories(topicsRoot).OrderBy(p => p, StringComparer.Ordinal))
        {
            var topicYamlPath = Path.Combine(topicDir, "topic.yaml");
            if (!File.Exists(topicYamlPath))
            {
                warnings.Add($"Skipping {Path.GetFileName(topicDir)}: missing topic.yaml");
                continue;
            }

            var topicManifest = deserializer.Deserialize<TopicManifest>(await File.ReadAllTextAsync(topicYamlPath, ct));
            var pillar = ParseEnum<Pillar>(topicManifest.Pillar, Pillar.Web);

            var topic = await db.Topics.FirstOrDefaultAsync(t => t.Id == topicManifest.Id, ct);
            if (topic is null)
            {
                topic = new Topic
                {
                    Id = topicManifest.Id,
                    Title = topicManifest.Title,
                    Summary = topicManifest.Summary
                };
                db.Topics.Add(topic);
            }

            topic.Title = topicManifest.Title;
            topic.Order = topicManifest.Order;
            topic.Pillar = pillar;
            topic.Summary = topicManifest.Summary;
            topic.PrerequisitesJson = JsonSerializer.Serialize(topicManifest.Prerequisites);
            topic.SkillTagsJson = JsonSerializer.Serialize(topicManifest.SkillTags);
            topic.LearningObjectivesJson = JsonSerializer.Serialize(topicManifest.LearningObjectives);
            topic.MaintainersJson = JsonSerializer.Serialize(topicManifest.Maintainers);
            topic.UpdatedAtUtc = DateTimeOffset.UtcNow;
            topicsSynced++;

            var docsDir = Path.Combine(topicDir, "docs");
            if (Directory.Exists(docsDir))
            {
                foreach (var mdFile in Directory.GetFiles(docsDir, "*.md").OrderBy(p => p, StringComparer.Ordinal))
                {
                    var docSlug = Path.GetFileNameWithoutExtension(mdFile);
                    var docId = $"{topic.Id}/{docSlug}";
                    var (meta, body) = ParseMarkdownFrontmatter(await File.ReadAllTextAsync(mdFile, ct), deserializer);

                    var doc = await db.DocModules.FirstOrDefaultAsync(d => d.Id == docId, ct);
                    if (doc is null)
                    {
                        doc = new DocModule
                        {
                            Id = docId,
                            TopicId = topic.Id,
                            Slug = docSlug,
                            Title = meta.Title,
                            MarkdownBody = body,
                            FilePath = mdFile
                        };
                        db.DocModules.Add(doc);
                    }

                    doc.Title = string.IsNullOrWhiteSpace(meta.Title) ? docSlug : meta.Title;
                    doc.Order = meta.Order;
                    doc.ReadTimeMinutes = meta.ReadTimeMinutes > 0 ? meta.ReadTimeMinutes : 5;
                    doc.Difficulty = string.IsNullOrWhiteSpace(meta.Difficulty) ? "beginner" : meta.Difficulty;
                    doc.AuthorsJson = JsonSerializer.Serialize(meta.Authors);
                    doc.MarkdownBody = body;
                    doc.FilePath = mdFile;
                    docsSynced++;
                }
            }

            var chalRoot = Path.Combine(topicDir, "challenges");
            if (Directory.Exists(chalRoot))
            {
                foreach (var chalDir in Directory.GetDirectories(chalRoot).OrderBy(p => p, StringComparer.Ordinal))
                {
                    var manifestPath = Path.Combine(chalDir, "challenge.yaml");
                    if (!File.Exists(manifestPath))
                    {
                        warnings.Add($"Skipping {chalDir}: missing challenge.yaml");
                        continue;
                    }

                    var rawYaml = await File.ReadAllTextAsync(manifestPath, ct);
                    List<string>? k3sFiles = null;
                    var preManifest = ChallengeManifest.DeserializeStrict(rawYaml);
                    if (preManifest.Runtime.Driver.Equals("k3s", StringComparison.OrdinalIgnoreCase) &&
                        !string.IsNullOrWhiteSpace(preManifest.Runtime.K3sManifestsDir))
                    {
                        var k3sDir = Path.Combine(chalDir, preManifest.Runtime.K3sManifestsDir);
                        if (Directory.Exists(k3sDir))
                        {
                            k3sFiles = new List<string>();
                            foreach (var kf in Directory.GetFiles(k3sDir, "*.y*ml").OrderBy(x => x, StringComparer.Ordinal))
                            {
                                k3sFiles.Add(await File.ReadAllTextAsync(kf, ct));
                            }
                        }
                    }

                    ChallengeManifest manifest;
                    try
                    {
                        manifest = ManifestSafetyValidator.ValidateChallengeYaml(
                            rawYaml,
                            requireDigestImages: !_opts.AllowLocalBuild,
                            k3sManifestFiles: k3sFiles);
                    }
                    catch (SafetyViolationException ex)
                    {
                        warnings.Add($"Challenge '{Path.GetFileName(chalDir)}' failed safety gate: {ex.Message}");
                        logger.LogWarning(ex, "Safety check rejected challenge {Challenge}", chalDir);
                        continue;
                    }

                    var writeupFile = Path.Combine(chalDir, manifest.Solution.WriteupPath);
                    var writeupMd = File.Exists(writeupFile)
                        ? await File.ReadAllTextAsync(writeupFile, ct)
                        : "# Writeup Unavailable\n\nNo walkthrough was provided.";
                    var verifyPath = Path.Combine(chalDir, manifest.Solution.VerifyScript);

                    var challenge = await db.Challenges.FirstOrDefaultAsync(c => c.Id == manifest.Id, ct);
                    if (challenge is null)
                    {
                        challenge = new Challenge
                        {
                            Id = manifest.Id,
                            TopicId = topic.Id,
                            Title = manifest.Title,
                            Summary = manifest.Summary,
                            ManifestYaml = rawYaml,
                            ContentDir = chalDir,
                            WriteupMarkdown = writeupMd,
                            VerifyScriptPath = verifyPath
                        };
                        db.Challenges.Add(challenge);
                    }

                    challenge.TopicId = topic.Id;
                    challenge.Title = manifest.Title;
                    challenge.Pillar = ParseEnum<Pillar>(manifest.Pillar, Pillar.Web);
                    challenge.Difficulty = ParseEnum<Difficulty>(manifest.Difficulty, Difficulty.Easy);
                    challenge.Points = manifest.Points;
                    challenge.TagsJson = JsonSerializer.Serialize(manifest.Tags);
                    challenge.AuthorsJson = JsonSerializer.Serialize(manifest.Authors);
                    challenge.Summary = manifest.Summary;
                    challenge.LearningOutcomesJson = JsonSerializer.Serialize(manifest.LearningOutcomes);
                    challenge.HintsJson = JsonSerializer.Serialize(manifest.Hints);
                    challenge.GuidedStepsJson = JsonSerializer.Serialize(manifest.GuidedSteps);
                    challenge.Driver = ParseEnum<RuntimeDriverType>(manifest.Runtime.Driver, RuntimeDriverType.Docker);
                    challenge.Protocol = manifest.Runtime.Protocol;
                    challenge.TtlMinutes = manifest.Runtime.TtlMinutes;
                    challenge.FlagMode = ParseFlagMode(manifest.Flag.Mode);
                    challenge.StaticFlagSha256 = manifest.Flag.StaticSha256;
                    challenge.ManifestYaml = rawYaml;
                    challenge.ContentDir = chalDir;
                    challenge.WriteupMarkdown = writeupMd;
                    challenge.VerifyScriptPath = verifyPath;
                    challenge.UpdatedAtUtc = DateTimeOffset.UtcNow;
                    challengesSynced++;
                }
            }
        }

        await db.SaveChangesAsync(ct);
        return new ContentSyncReport(topicsSynced, docsSynced, challengesSynced, warnings);
    }

    private static (DocFrontmatter Meta, string Body) ParseMarkdownFrontmatter(string raw, IDeserializer deserializer)
    {
        if (!raw.StartsWith("---", StringComparison.Ordinal))
        {
            return (new DocFrontmatter(), raw);
        }

        var secondIdx = raw.IndexOf("---", 3, StringComparison.Ordinal);
        if (secondIdx < 0)
        {
            return (new DocFrontmatter(), raw);
        }

        var yamlPart = raw[3..secondIdx];
        var body = raw[(secondIdx + 3)..].TrimStart('\r', '\n');
        var meta = deserializer.Deserialize<DocFrontmatter>(yamlPart) ?? new DocFrontmatter();
        return (meta, body);
    }

    private static T ParseEnum<T>(string raw, T fallback) where T : struct, Enum =>
        Enum.TryParse<T>(raw, ignoreCase: true, out var val) ? val : fallback;

    private static FlagMode ParseFlagMode(string raw) => raw.ToLowerInvariant() switch
    {
        "dynamic_file" => FlagMode.DynamicFile,
        "datastore_init" => FlagMode.DatastoreInit,
        "static_hash" => FlagMode.StaticHash,
        _ => FlagMode.DynamicFile
    };

    private sealed class DocFrontmatter
    {
        public string Title { get; set; } = string.Empty;
        public int Order { get; set; } = 1;
        public int ReadTimeMinutes { get; set; } = 5;
        public string Difficulty { get; set; } = "beginner";
        public List<string> Authors { get; set; } = [];
    }
}
