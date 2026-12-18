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

            var topics = await query
                .OrderBy(t => t.Order)
                .Skip(boundedOffset)
                .Take(boundedLimit)
                .ToListAsync(ct);

            var completedDocs = userId is null
                ? []
                : await db.DocProgress.Where(d => d.UserId == userId.Value).Select(d => d.DocModuleId).ToHashSetAsync(ct);
            var solvedChals = userId is null
                ? []
                : await db.Submissions.Where(s => s.UserId == userId.Value && s.IsCorrect).Select(s => s.ChallengeId).ToHashSetAsync(ct);

            var dtos = topics.Select(t => new TopicSummaryDto(
                t.Id,
                t.Title,
                t.Order,
                t.Pillar.ToString().ToLowerInvariant(),
                t.Summary,
                DeserializeList(t.PrerequisitesJson),
                DeserializeList(t.SkillTagsJson),
                t.Docs.Count,
                t.Docs.Count(d => completedDocs.Contains(d.Id)),
                t.Challenges.Count,
                t.Challenges.Count(c => solvedChals.Contains(c.Id))
            )).ToList();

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
            var submissions = userId is null
                ? []
                : await db.Submissions.Where(s => s.UserId == userId.Value && s.IsCorrect).ToListAsync(ct);
            var reveals = userId is null
                ? []
                : await db.WriteupReveals.Where(w => w.UserId == userId.Value).Select(w => w.ChallengeId).ToHashSetAsync(ct);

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

            var challenges = topic.Challenges.OrderBy(c => c.Points).Select(c =>
            {
                var solve = submissions.FirstOrDefault(s => s.ChallengeId == c.Id);
                return new ChallengeSummaryDto(
                    c.Id,
                    c.TopicId,
                    c.Title,
                    c.Pillar.ToString().ToLowerInvariant(),
                    c.Difficulty.ToString().ToLowerInvariant(),
                    c.Points,
                    DeserializeList(c.TagsJson),
                    DeserializeAuthors(c.AuthorsJson),
                    c.Summary,
                    c.Driver.ToString().ToLowerInvariant(),
                    c.Protocol,
                    c.TtlMinutes,
                    solve is not null,
                    solve?.IsGuided ?? false,
                    reveals.Contains(c.Id)
                );
            }).ToList();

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
