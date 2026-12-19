using EthicalHacking.Api.Auth;
using EthicalHacking.Api.Contracts;
using EthicalHacking.Core.Entities;
using EthicalHacking.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace EthicalHacking.Api.Endpoints;

public static class SearchEndpoints
{
    public static IEndpointRouteBuilder MapSearchEndpoints(this IEndpointRouteBuilder app)
    {
        app.MapGet("/api/v1/search", async (
            string? q,
            string? pillar,
            string? difficulty,
            string? driver,
            string? tag,
            string? tags,
            string? status,
            string? writeup,
            string? completion,
            int? limit,
            HttpContext http,
            RangeDbContext db,
            CancellationToken ct) =>
        {
            var boundedLimit = Math.Clamp(limit ?? 50, 1, 100);
            var userId = http.User.Identity?.IsAuthenticated == true ? http.User.GetUserId() : (Guid?)null;
            var filterTags = CatalogQueryHelpers.ParseTagFilters(tag, tags);

            var allTopics = await db.Topics
                .Include(t => t.Docs)
                .Include(t => t.Challenges)
                .OrderBy(t => t.Order)
                .ToListAsync(ct);

            var topicTitleMap = allTopics.ToDictionary(t => t.Id, t => t.Title, StringComparer.Ordinal);
            var topicPillarMap = allTopics.ToDictionary(t => t.Id, t => t.Pillar, StringComparer.Ordinal);
            var topicTagsMap = allTopics.ToDictionary(
                t => t.Id,
                t => TopicEndpoints.DeserializeList(t.SkillTagsJson)
                    .Concat(t.Challenges.SelectMany(c => TopicEndpoints.DeserializeList(c.TagsJson)))
                    .Distinct(StringComparer.OrdinalIgnoreCase)
                    .ToList(),
                StringComparer.Ordinal);

            var allChallenges = allTopics.SelectMany(t => t.Challenges).OrderBy(c => c.TopicId).ThenBy(c => c.Points).ToList();
            var allChallengeDtos = await CatalogQueryHelpers.BuildChallengeDtosAsync(db, allChallenges, userId, topicTitleMap, ct);
            var availableTags = CatalogQueryHelpers.ComputeTagFacets(allTopics, allChallengeDtos);

            Pillar? parsedPillar = !string.IsNullOrWhiteSpace(pillar) && Enum.TryParse<Pillar>(pillar, true, out var pv)
                ? pv
                : null;
            Difficulty? parsedDiff = !string.IsNullOrWhiteSpace(difficulty) && Enum.TryParse<Difficulty>(difficulty, true, out var dv)
                ? dv
                : null;

            var filteredChallenges = allChallengeDtos
                .Where(dto =>
                    (parsedPillar is null || string.Equals(dto.Pillar, parsedPillar.Value.ToString(), StringComparison.OrdinalIgnoreCase)) &&
                    (parsedDiff is null || string.Equals(dto.Difficulty, parsedDiff.Value.ToString(), StringComparison.OrdinalIgnoreCase)) &&
                    CatalogQueryHelpers.MatchesChallengeFilters(dto, filterTags, q, driver, status, writeup))
                .Take(boundedLimit)
                .ToList();

            var completedDocIds = userId is null
                ? []
                : await db.DocProgress
                    .Where(d => d.UserId == userId.Value)
                    .Select(d => d.DocModuleId)
                    .ToHashSetAsync(ct);

            var allDocs = allTopics.SelectMany(t => t.Docs).OrderBy(d => d.TopicId).ThenBy(d => d.Order).ToList();
            var filteredDocs = allDocs
                .Where(d =>
                {
                    if (parsedPillar is not null && topicPillarMap.GetValueOrDefault(d.TopicId) != parsedPillar.Value)
                        return false;
                    if (!string.IsNullOrWhiteSpace(difficulty) && !string.Equals(d.Difficulty, difficulty, StringComparison.OrdinalIgnoreCase))
                        return false;

                    var parentTags = topicTagsMap.GetValueOrDefault(d.TopicId) ?? [];
                    if (!CatalogQueryHelpers.MatchesAllTags(filterTags, parentTags)) return false;

                    var isCompleted = completedDocIds.Contains(d.Id);
                    if (string.Equals(completion, "modules_done", StringComparison.OrdinalIgnoreCase) && !isCompleted)
                        return false;
                    if (string.Equals(completion, "not_started", StringComparison.OrdinalIgnoreCase) && isCompleted)
                        return false;

                    return CatalogQueryHelpers.MatchesKeyword(
                        q,
                        d.Title,
                        d.Slug,
                        d.TopicId,
                        topicTitleMap.GetValueOrDefault(d.TopicId),
                        string.Join(' ', parentTags));
                })
                .Take(boundedLimit)
                .Select(d => new DocSearchResultDto(
                    d.Id,
                    d.TopicId,
                    topicTitleMap.GetValueOrDefault(d.TopicId, d.TopicId),
                    d.Slug,
                    d.Title,
                    topicPillarMap.GetValueOrDefault(d.TopicId).ToString().ToLowerInvariant(),
                    d.ReadTimeMinutes,
                    d.Difficulty,
                    completedDocIds.Contains(d.Id)))
                .ToList();

            var matchingTopics = allTopics
                .Where(t =>
                {
                    if (parsedPillar is not null && t.Pillar != parsedPillar.Value) return false;
                    var combinedTags = topicTagsMap[t.Id]
                        .Concat(t.Challenges.SelectMany(c => TopicEndpoints.DeserializeList(c.TagsJson)))
                        .ToList();
                    if (!CatalogQueryHelpers.MatchesAllTags(filterTags, combinedTags)) return false;
                    return CatalogQueryHelpers.MatchesKeyword(
                        q,
                        t.Id,
                        t.Title,
                        t.Summary,
                        string.Join(' ', combinedTags),
                        string.Join(' ', t.Docs.Select(d => d.Title)),
                        string.Join(' ', t.Challenges.Select(c => c.Title)));
                })
                .ToList();

            var filteredTopics = (await CatalogQueryHelpers.BuildTopicDtosAsync(db, matchingTopics, userId, ct))
                .Where(dto => CatalogQueryHelpers.MatchesTopicCompletionFilter(dto, completion))
                .Take(boundedLimit)
                .ToList();

            return Results.Ok(new CatalogSearchResponse(
                q?.Trim() ?? string.Empty,
                filteredTopics,
                filteredDocs,
                filteredChallenges,
                availableTags));
        }).WithTags("Search");

        return app;
    }
}
