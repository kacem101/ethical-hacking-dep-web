using System.Text.Json;
using EthicalHacking.Api.Auth;
using EthicalHacking.Api.Contracts;
using EthicalHacking.Core.Entities;
using EthicalHacking.Core.Interfaces;
using EthicalHacking.Core.Manifests;
using EthicalHacking.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace EthicalHacking.Api.Endpoints;

public static class ChallengeEndpoints
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    public static IEndpointRouteBuilder MapChallengeEndpoints(this IEndpointRouteBuilder app)
    {
        var group = app.MapGroup("/api/v1/challenges").WithTags("Challenges");

        group.MapGet("/", async (
            string? pillar,
            string? topic,
            string? difficulty,
            int? limit,
            int? offset,
            HttpContext http,
            RangeDbContext db,
            CancellationToken ct) =>
        {
            var boundedLimit = Math.Clamp(limit ?? 50, 1, 100);
            var boundedOffset = Math.Max(offset ?? 0, 0);
            var userId = http.User.Identity?.IsAuthenticated == true ? http.User.GetUserId() : (Guid?)null;

            var query = db.Challenges.AsQueryable();
            if (!string.IsNullOrWhiteSpace(pillar) && Enum.TryParse<Pillar>(pillar, true, out var p))
                query = query.Where(c => c.Pillar == p);
            if (!string.IsNullOrWhiteSpace(topic))
                query = query.Where(c => c.TopicId == topic);
            if (!string.IsNullOrWhiteSpace(difficulty) && Enum.TryParse<Difficulty>(difficulty, true, out var d))
                query = query.Where(c => c.Difficulty == d);

            var items = await query.OrderBy(c => c.TopicId).ThenBy(c => c.Points)
                .Skip(boundedOffset).Take(boundedLimit).ToListAsync(ct);

            var solves = userId is null ? [] : await db.Submissions.Where(s => s.UserId == userId.Value && s.IsCorrect).ToListAsync(ct);
            var reveals = userId is null ? [] : await db.WriteupReveals.Where(w => w.UserId == userId.Value).Select(w => w.ChallengeId).ToHashSetAsync(ct);

            return Results.Ok(items.Select(c =>
            {
                var solve = solves.FirstOrDefault(s => s.ChallengeId == c.Id);
                return new ChallengeSummaryDto(
                    c.Id, c.TopicId, c.Title,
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
                    reveals.Contains(c.Id));
            }));
        });

        group.MapGet("/{id}", async (string id, HttpContext http, RangeDbContext db, CancellationToken ct) =>
        {
            var c = await db.Challenges.FirstOrDefaultAsync(x => x.Id == id, ct);
            if (c is null)
            {
                return Results.Problem(title: "Challenge not found", detail: $"No challenge '{id}' exists.", statusCode: 404);
            }

            var userId = http.User.Identity?.IsAuthenticated == true ? http.User.GetUserId() : (Guid?)null;
            var solve = userId is null ? null : await db.Submissions.FirstOrDefaultAsync(s => s.UserId == userId.Value && s.ChallengeId == c.Id && s.IsCorrect, ct);
            var revealed = userId is not null && await db.WriteupReveals.AnyAsync(w => w.UserId == userId.Value && w.ChallengeId == c.Id, ct);
            var unlockedHintIds = userId is null
                ? []
                : await db.HintUnlocks.Where(h => h.UserId == userId.Value && h.ChallengeId == c.Id).Select(h => h.HintId).ToHashSetAsync(ct);

            LabInstanceDto? activeDto = null;
            if (userId is not null)
            {
                var active = await db.LabInstances
                    .Where(i => i.UserId == userId.Value && i.ChallengeId == c.Id && (i.Status == InstanceStatus.Running || i.Status == InstanceStatus.Starting))
                    .OrderByDescending(i => i.CreatedAtUtc)
                    .FirstOrDefaultAsync(ct);
                if (active is not null)
                {
                    activeDto = new LabInstanceDto(
                        active.Id, active.ShortId, active.ChallengeId,
                        active.Driver.ToString().ToLowerInvariant(), active.Protocol,
                        active.AccessUrl, active.HostHeader, active.Status.ToString().ToLowerInvariant(),
                        active.ErrorDetail, active.CreatedAtUtc, active.ExpiresAtUtc);
                }
            }

            var rawHints = JsonSerializer.Deserialize<List<HintManifest>>(c.HintsJson, JsonOpts) ?? [];
            var hintDtos = rawHints.Select(h =>
            {
                var unlocked = unlockedHintIds.Contains(h.Id) || solve is not null;
                return new HintDto(h.Id, h.CostPoints, unlocked, unlocked ? h.Text : null);
            }).ToList();

            return Results.Ok(new ChallengeDetailDto(
                c.Id, c.TopicId, c.Title,
                c.Pillar.ToString().ToLowerInvariant(),
                c.Difficulty.ToString().ToLowerInvariant(),
                c.Points,
                TopicEndpoints.DeserializeList(c.TagsJson),
                TopicEndpoints.DeserializeAuthors(c.AuthorsJson),
                c.Summary,
                TopicEndpoints.DeserializeList(c.LearningOutcomesJson),
                hintDtos,
                c.Driver.ToString().ToLowerInvariant(),
                c.Protocol,
                c.TtlMinutes,
                c.FlagMode.ToString(),
                solve is not null,
                solve?.IsGuided ?? false,
                revealed,
                activeDto));
        });

        group.MapPost("/{id}/submit", async (
            string id,
            SubmitFlagRequest req,
            HttpContext http,
            RangeDbContext db,
            IFlagService flagService,
            CancellationToken ct) =>
        {
            var userId = http.User.GetUserId();
            var challenge = await db.Challenges.FirstOrDefaultAsync(c => c.Id == id, ct);
            if (challenge is null)
            {
                return Results.Problem(title: "Challenge not found", detail: $"No challenge '{id}' exists.", statusCode: 404);
            }

            var existingSolve = await db.Submissions.FirstOrDefaultAsync(
                s => s.UserId == userId && s.ChallengeId == id && s.IsCorrect, ct);
            if (existingSolve is not null)
            {
                return Results.Ok(new SubmitFlagResponse(true, true, existingSolve.IsGuided, 0, "Challenge already solved."));
            }

            var activeInstance = await db.LabInstances
                .Where(i => i.UserId == userId && i.ChallengeId == id && i.Status == InstanceStatus.Running)
                .OrderByDescending(i => i.CreatedAtUtc)
                .FirstOrDefaultAsync(ct);

            var correct = flagService.VerifyFlag(challenge, activeInstance, req.Flag);
            var revealedBefore = await db.WriteupReveals.AnyAsync(w => w.UserId == userId && w.ChallengeId == id, ct);

            var unlockedCost = await db.HintUnlocks
                .Where(h => h.UserId == userId && h.ChallengeId == id)
                .SumAsync(h => h.CostPoints, ct);

            var awarded = correct ? Math.Max(10, challenge.Points - unlockedCost) : 0;

            db.Submissions.Add(new Submission
            {
                UserId = userId,
                ChallengeId = id,
                SubmittedFlagHash = flagService.HashFlag(req.Flag),
                IsCorrect = correct,
                IsGuided = correct && revealedBefore,
                PointsAwarded = awarded
            });
            await db.SaveChangesAsync(ct);

            var msg = correct
                ? (revealedBefore ? "Correct flag! Logged as a guided solve." : "Correct flag! Independent solve recorded.")
                : "Incorrect flag. Keep digging or check a hint / Show Writeup.";
            return Results.Ok(new SubmitFlagResponse(correct, false, correct && revealedBefore, awarded, msg));
        }).RequireAuthorization().RequireRateLimiting("flags");

        group.MapPost("/{id}/hints/{hintId}/unlock", async (string id, string hintId, HttpContext http, RangeDbContext db, CancellationToken ct) =>
        {
            var userId = http.User.GetUserId();
            var challenge = await db.Challenges.FirstOrDefaultAsync(c => c.Id == id, ct);
            if (challenge is null)
            {
                return Results.Problem(title: "Challenge not found", statusCode: 404);
            }

            var hints = JsonSerializer.Deserialize<List<HintManifest>>(challenge.HintsJson, JsonOpts) ?? [];
            var hint = hints.FirstOrDefault(h => h.Id == hintId);
            if (hint is null)
            {
                return Results.Problem(title: "Hint not found", statusCode: 404);
            }

            if (!await db.HintUnlocks.AnyAsync(u => u.UserId == userId && u.ChallengeId == id && u.HintId == hintId, ct))
            {
                db.HintUnlocks.Add(new HintUnlock
                {
                    UserId = userId,
                    ChallengeId = id,
                    HintId = hintId,
                    CostPoints = hint.CostPoints
                });
                await db.SaveChangesAsync(ct);
            }

            return Results.Ok(new HintDto(hint.Id, hint.CostPoints, true, hint.Text));
        }).RequireAuthorization();

        return app;
    }
}
