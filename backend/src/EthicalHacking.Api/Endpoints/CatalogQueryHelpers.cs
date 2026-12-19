using EthicalHacking.Api.Contracts;
using EthicalHacking.Core.Entities;
using EthicalHacking.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace EthicalHacking.Api.Endpoints;

internal static class CatalogQueryHelpers
{
    internal static bool HasOfficialWriteup(string? markdown) =>
        !string.IsNullOrWhiteSpace(markdown) &&
        !markdown.TrimStart().StartsWith("# Writeup Unavailable", StringComparison.OrdinalIgnoreCase);

    internal static HashSet<string> ParseTagFilters(string? tag, string? tags)
    {
        var result = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var raw in new[] { tag, tags })
        {
            if (string.IsNullOrWhiteSpace(raw)) continue;
            foreach (var part in raw.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
            {
                var cleaned = part.TrimStart('#').Trim();
                if (!string.IsNullOrEmpty(cleaned))
                {
                    result.Add(cleaned);
                }
            }
        }
        return result;
    }

    internal static bool MatchesKeyword(string? query, params string?[] fields)
    {
        if (string.IsNullOrWhiteSpace(query)) return true;
        var terms = query.Split(' ', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        if (terms.Length == 0) return true;

        return terms.All(term =>
        {
            var normalized = term.TrimStart('#');
            return fields.Any(f => !string.IsNullOrEmpty(f) && f.Contains(normalized, StringComparison.OrdinalIgnoreCase));
        });
    }

    internal static bool MatchesAllTags(IReadOnlySet<string> filterTags, IReadOnlyCollection<string> itemTags)
    {
        if (filterTags.Count == 0) return true;
        if (itemTags.Count == 0) return false;
        var itemSet = new HashSet<string>(itemTags, StringComparer.OrdinalIgnoreCase);
        return filterTags.All(t => itemSet.Contains(t));
    }

    internal static bool MatchesChallengeFilters(
        ChallengeSummaryDto dto,
        IReadOnlySet<string> filterTags,
        string? query,
        string? driver,
        string? status,
        string? writeup)
    {
        if (!string.IsNullOrWhiteSpace(driver) && !string.Equals(dto.Driver, driver, StringComparison.OrdinalIgnoreCase))
        {
            return false;
        }

        if (!MatchesAllTags(filterTags, dto.Tags))
        {
            return false;
        }

        if (!MatchesKeyword(
                query,
                dto.Id,
                dto.Title,
                dto.Summary,
                dto.TopicId,
                dto.TopicTitle,
                dto.Pillar,
                dto.Difficulty,
                dto.Driver,
                string.Join(' ', dto.Tags),
                string.Join(' ', dto.Authors.Select(a => a.Name))))
        {
            return false;
        }

        if (!string.IsNullOrWhiteSpace(status))
        {
            var normalizedStatus = status.Trim().ToLowerInvariant();
            var match = normalizedStatus switch
            {
                "all" => true,
                "solved" => dto.IsSolved,
                "unsolved" or "todo" => !dto.IsSolved,
                "independent" => dto.IsSolved && !dto.IsGuidedSolve,
                "guided" => dto.IsSolved && dto.IsGuidedSolve,
                "running" or "active" => dto.ActiveInstance is not null,
                _ => true
            };
            if (!match) return false;
        }

        if (!string.IsNullOrWhiteSpace(writeup))
        {
            var normalizedWriteup = writeup.Trim().ToLowerInvariant();
            var match = normalizedWriteup switch
            {
                "all" => true,
                "available" => dto.HasWriteup,
                "unavailable" or "none" => !dto.HasWriteup,
                "revealed" => dto.WriteupRevealed,
                "notes" => dto.StudyNotesCount > 0,
                _ => true
            };
            if (!match) return false;
        }

        return true;
    }

    internal static bool MatchesTopicCompletionFilter(TopicSummaryDto dto, string? completion)
    {
        if (string.IsNullOrWhiteSpace(completion)) return true;
        return completion.Trim().ToLowerInvariant() switch
        {
            "all" => true,
            "completed" => (dto.DocsCount + dto.ChallengesCount) > 0
                && dto.DocsCompleted == dto.DocsCount
                && dto.ChallengesSolved == dto.ChallengesCount,
            "modules_done" => dto.DocsCount > 0 && dto.DocsCompleted == dto.DocsCount,
            "labs_done" => dto.ChallengesCount > 0 && dto.ChallengesSolved == dto.ChallengesCount,
            "in_progress" => (dto.DocsCompleted > 0 || dto.ChallengesSolved > 0)
                && (dto.DocsCompleted < dto.DocsCount || dto.ChallengesSolved < dto.ChallengesCount),
            "not_started" => dto.DocsCompleted == 0 && dto.ChallengesSolved == 0,
            "running" or "active" => dto.ActiveInstancesCount > 0,
            _ => true
        };
    }

    internal static async Task<List<ChallengeSummaryDto>> BuildChallengeDtosAsync(
        RangeDbContext db,
        IReadOnlyCollection<Challenge> challenges,
        Guid? userId,
        IReadOnlyDictionary<string, string>? topicTitles,
        CancellationToken ct)
    {
        if (challenges.Count == 0) return [];

        var challengeIds = challenges.Select(c => c.Id).ToHashSet(StringComparer.Ordinal);

        var titleMap = topicTitles ?? await db.Topics
            .ToDictionaryAsync(t => t.Id, t => t.Title, ct);

        var noteCounts = await db.StudyNotes
            .Where(n => challengeIds.Contains(n.ChallengeId))
            .GroupBy(n => n.ChallengeId)
            .Select(g => new { ChallengeId = g.Key, Count = g.Count() })
            .ToDictionaryAsync(x => x.ChallengeId, x => x.Count, ct);

        var solves = userId is null
            ? new Dictionary<string, Submission>()
            : (await db.Submissions
                    .Where(s => s.UserId == userId.Value && s.IsCorrect && challengeIds.Contains(s.ChallengeId))
                    .ToListAsync(ct))
                .GroupBy(s => s.ChallengeId)
                .ToDictionary(g => g.Key, g => g.First());

        var reveals = userId is null
            ? []
            : await db.WriteupReveals
                .Where(w => w.UserId == userId.Value && challengeIds.Contains(w.ChallengeId))
                .Select(w => w.ChallengeId)
                .ToHashSetAsync(ct);

        var activeInstances = userId is null
            ? new Dictionary<string, LabInstanceDto>()
            : (await db.LabInstances
                    .Where(i => i.UserId == userId.Value
                                && challengeIds.Contains(i.ChallengeId)
                                && (i.Status == InstanceStatus.Running || i.Status == InstanceStatus.Starting))
                    .OrderByDescending(i => i.CreatedAtUtc)
                    .ToListAsync(ct))
                .GroupBy(i => i.ChallengeId)
                .ToDictionary(g => g.Key, g => InstanceEndpoints.ToDto(g.First()));

        return challenges.Select(c =>
        {
            solves.TryGetValue(c.Id, out var solve);
            activeInstances.TryGetValue(c.Id, out var activeDto);
            titleMap.TryGetValue(c.TopicId, out var topicTitle);
            return new ChallengeSummaryDto(
                c.Id,
                c.TopicId,
                c.Title,
                c.Pillar.ToString().ToLowerInvariant(),
                c.Difficulty.ToString().ToLowerInvariant(),
                c.Points,
                TopicEndpoints.DeserializeList(c.TagsJson),
                TopicEndpoints.DeserializeAuthors(c.AuthorsJson),
                c.Summary,
                c.Driver.ToString().ToLowerInvariant(),
                c.Protocol,
                c.TtlMinutes,
                solve is not null,
                solve?.IsGuided ?? false,
                reveals.Contains(c.Id),
                HasOfficialWriteup(c.WriteupMarkdown),
                noteCounts.GetValueOrDefault(c.Id),
                topicTitle ?? c.TopicId,
                activeDto);
        }).ToList();
    }

    internal static async Task<List<TopicSummaryDto>> BuildTopicDtosAsync(
        RangeDbContext db,
        IReadOnlyCollection<Topic> topics,
        Guid? userId,
        CancellationToken ct)
    {
        if (topics.Count == 0) return [];

        var completedDocs = userId is null
            ? []
            : await db.DocProgress
                .Where(d => d.UserId == userId.Value)
                .Select(d => d.DocModuleId)
                .ToHashSetAsync(ct);

        var solves = userId is null
            ? new Dictionary<string, Submission>()
            : (await db.Submissions
                    .Where(s => s.UserId == userId.Value && s.IsCorrect)
                    .ToListAsync(ct))
                .GroupBy(s => s.ChallengeId)
                .ToDictionary(g => g.Key, g => g.First());

        var activeChallengeIds = userId is null
            ? []
            : await db.LabInstances
                .Where(i => i.UserId == userId.Value
                            && (i.Status == InstanceStatus.Running || i.Status == InstanceStatus.Starting))
                .Select(i => i.ChallengeId)
                .ToListAsync(ct);
        var activeCountByChallenge = activeChallengeIds
            .GroupBy(id => id, StringComparer.Ordinal)
            .ToDictionary(g => g.Key, g => g.Count(), StringComparer.Ordinal);

        return topics.Select(t =>
        {
            var solvedChals = t.Challenges.Where(c => solves.ContainsKey(c.Id)).ToList();
            var independentCount = solvedChals.Count(c => !solves[c.Id].IsGuided);
            var guidedCount = solvedChals.Count(c => solves[c.Id].IsGuided);
            var writeupCount = t.Challenges.Count(c => HasOfficialWriteup(c.WriteupMarkdown));
            var activeCount = t.Challenges.Sum(c => activeCountByChallenge.GetValueOrDefault(c.Id));

            return new TopicSummaryDto(
                t.Id,
                t.Title,
                t.Order,
                t.Pillar.ToString().ToLowerInvariant(),
                t.Summary,
                TopicEndpoints.DeserializeList(t.PrerequisitesJson),
                TopicEndpoints.DeserializeList(t.SkillTagsJson),
                t.Docs.Count,
                t.Docs.Count(d => completedDocs.Contains(d.Id)),
                t.Challenges.Count,
                solvedChals.Count,
                independentCount,
                guidedCount,
                writeupCount,
                activeCount);
        }).ToList();
    }

    internal static List<TagFacetDto> ComputeTagFacets(
        IEnumerable<Topic> topics,
        IEnumerable<ChallengeSummaryDto> challenges)
    {
        var topicCounts = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        var chalCounts = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        var solvedCounts = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        var canonicalName = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

        foreach (var t in topics)
        {
            foreach (var rawTag in TopicEndpoints.DeserializeList(t.SkillTagsJson))
            {
                canonicalName.TryAdd(rawTag, rawTag);
                topicCounts[rawTag] = topicCounts.GetValueOrDefault(rawTag) + 1;
            }
        }

        foreach (var c in challenges)
        {
            foreach (var rawTag in c.Tags)
            {
                canonicalName.TryAdd(rawTag, rawTag);
                chalCounts[rawTag] = chalCounts.GetValueOrDefault(rawTag) + 1;
                if (c.IsSolved)
                {
                    solvedCounts[rawTag] = solvedCounts.GetValueOrDefault(rawTag) + 1;
                }
            }
        }

        return canonicalName.Values
            .Select(tag => new TagFacetDto(
                tag,
                topicCounts.GetValueOrDefault(tag),
                chalCounts.GetValueOrDefault(tag),
                solvedCounts.GetValueOrDefault(tag)))
            .OrderByDescending(f => f.ChallengeCount)
            .ThenByDescending(f => f.TopicCount)
            .ThenBy(f => f.Tag, StringComparer.OrdinalIgnoreCase)
            .ToList();
    }
}
