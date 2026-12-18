using System.Text.Json;
using EthicalHacking.Api.Auth;
using EthicalHacking.Api.Contracts;
using EthicalHacking.Core.Entities;
using EthicalHacking.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace EthicalHacking.Api.Endpoints;

public static class TopicEndpoints
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    public static IEndpointRouteBuilder MapTopicEndpoints(this IEndpointRouteBuilder app)
    {
        var group = app.MapGroup("/api/v1").WithTags("Topics");

        group.MapGet("/topics", async (
            string? pillar,
            string? q,
            string? tag,
            string? tags,
            string? completion,
            int? limit,
            int? offset,
            HttpContext http,
            RangeDbContext db,
            CancellationToken ct) =>
        {
            var boundedLimit = Math.Clamp(limit ?? 50, 1, 100);
            var boundedOffset = Math.Max(offset ?? 0, 0);
            var userId = http.User.Identity?.IsAuthenticated == true ? http.User.GetUserId() : (Guid?)null;

            var query = db.Topics
                .Include(t => t.Docs)
                .Include(t => t.Challenges)
                .AsQueryable();

            if (!string.IsNullOrWhiteSpace(pillar) && Enum.TryParse<Pillar>(pillar, true, out var parsedPillar))
            {
                query = query.Where(t => t.Pillar == parsedPillar);
            }

            var topics = await query.OrderBy(t => t.Order).ToListAsync(ct);
            var filterTags = CatalogQueryHelpers.ParseTagFilters(tag, tags);

            var matchingTopics = topics.Where(t =>
            {
                var topicAndChallengeTags = DeserializeList(t.SkillTagsJson)
                    .Concat(t.Challenges.SelectMany(c => DeserializeList(c.TagsJson)))
                    .ToList();
                if (!CatalogQueryHelpers.MatchesAllTags(filterTags, topicAndChallengeTags)) return false;

                return CatalogQueryHelpers.MatchesKeyword(
                    q,
                    t.Id,
                    t.Title,
                    t.Summary,
                    string.Join(' ', topicAndChallengeTags),
                    string.Join(' ', t.Docs.Select(d => d.Title)),
                    string.Join(' ', t.Challenges.Select(c => c.Title)));
            }).ToList();

            var dtos = (await CatalogQueryHelpers.BuildTopicDtosAsync(db, matchingTopics, userId, ct))
                .Where(dto => CatalogQueryHelpers.MatchesTopicCompletionFilter(dto, completion))
                .Skip(boundedOffset)
                .Take(boundedLimit)
                .ToList();

            return Results.Ok(dtos);
        });

        group.MapGet("/topics/{slug}", async (string slug, HttpContext http, RangeDbContext db, CancellationToken ct) =>
        {
            var topic = await db.Topics
                .Include(t => t.Docs)
                .Include(t => t.Challenges)
                .FirstOrDefaultAsync(t => t.Id == slug, ct);

            if (topic is null)
            {
                return Results.Problem(title: "Topic not found", detail: $"No topic '{slug}' exists.", statusCode: 404);
            }

            var userId = http.User.Identity?.IsAuthenticated == true ? http.User.GetUserId() : (Guid?)null;
            var completedDocs = userId is null
                ? []
                : await db.DocProgress.Where(d => d.UserId == userId.Value).Select(d => d.DocModuleId).ToHashSetAsync(ct);

            var docs = topic.Docs.OrderBy(d => d.Order).Select(d => new DocModuleDto(
                d.Id,
                d.Slug,
                d.Title,
                d.Order,
                d.ReadTimeMinutes,
                d.Difficulty,
                DeserializeList(d.AuthorsJson),
                d.MarkdownBody,
                completedDocs.Contains(d.Id)
            )).ToList();

            var titleMap = new Dictionary<string, string>(StringComparer.Ordinal) { [topic.Id] = topic.Title };
            var challenges = await CatalogQueryHelpers.BuildChallengeDtosAsync(
                db,
                topic.Challenges.OrderBy(c => c.Points).ToList(),
                userId,
                titleMap,
                ct);

            return Results.Ok(new TopicDetailDto(
                topic.Id,
                topic.Title,
                topic.Order,
                topic.Pillar.ToString().ToLowerInvariant(),
                topic.Summary,
                DeserializeList(topic.PrerequisitesJson),
                DeserializeList(topic.SkillTagsJson),
                DeserializeList(topic.LearningObjectivesJson),
                DeserializeList(topic.MaintainersJson),
                docs,
                challenges));
        });

        group.MapPost("/topics/{topicSlug}/docs/{docSlug}/complete", async (
            string topicSlug,
            string docSlug,
            HttpContext http,
            RangeDbContext db,
            CancellationToken ct) =>
        {
            var userId = http.User.GetUserId();
            var docId = $"{topicSlug}/{docSlug}";

            if (!await db.DocModules.AnyAsync(d => d.Id == docId, ct))
            {
                return Results.Problem(title: "Doc module not found", detail: $"No doc '{docId}' exists.", statusCode: 404);
            }

            var exists = await db.DocProgress.AnyAsync(p => p.UserId == userId && p.DocModuleId == docId, ct);
            if (!exists)
            {
                db.DocProgress.Add(new DocProgress { UserId = userId, DocModuleId = docId });
                await db.SaveChangesAsync(ct);
            }

            return Results.Ok(new { docId, completed = true });
        }).RequireAuthorization();

        return app;
    }

    internal static IReadOnlyList<string> DeserializeList(string json) =>
        JsonSerializer.Deserialize<List<string>>(json, JsonOpts) ?? [];

    internal static IReadOnlyList<AuthorDto> DeserializeAuthors(string json) =>
        JsonSerializer.Deserialize<List<AuthorDto>>(json, JsonOpts) ?? [];
}
