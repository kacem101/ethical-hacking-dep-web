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
            string? driver,
            string? q,
            string? tag,
            string? tags,
            string? status,
            string? writeup,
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
            if (!string.IsNullOrWhiteSpace(driver) && Enum.TryParse<RuntimeDriverType>(driver, true, out var drv))
                query = query.Where(c => c.Driver == drv);

            var items = await query.OrderBy(c => c.TopicId).ThenBy(c => c.Points).ToListAsync(ct);
            var dtos = await CatalogQueryHelpers.BuildChallengeDtosAsync(db, items, userId, null, ct);

            var filterTags = CatalogQueryHelpers.ParseTagFilters(tag, tags);
            var filtered = dtos
                .Where(dto => CatalogQueryHelpers.MatchesChallengeFilters(dto, filterTags, q, driver, status, writeup))
                .Skip(boundedOffset)
                .Take(boundedLimit)
                .ToList();

            return Results.Ok(filtered);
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
            var notesCount = await db.StudyNotes.CountAsync(n => n.ChallengeId == c.Id, ct);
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
                    activeDto = InstanceEndpoints.ToDto(active);
                }
            }

            var rawHints = JsonSerializer.Deserialize<List<HintManifest>>(c.HintsJson, JsonOpts) ?? [];
            var hintDtos = rawHints.Select(h =>
            {
                var unlocked = unlockedHintIds.Contains(h.Id) || solve is not null;
                return new HintDto(h.Id, h.CostPoints, unlocked, unlocked ? h.Text : null);
            }).ToList();

            var guideActivation = userId is null
                ? null
                : await db.ChallengeGuideActivations.FirstOrDefaultAsync(g => g.UserId == userId.Value && g.ChallengeId == c.Id, ct);
            var mindsetGuide = BuildGuideState(c, guideActivation, solve is not null);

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
                activeDto,
                CatalogQueryHelpers.HasOfficialWriteup(c.WriteupMarkdown),
                notesCount,
                mindsetGuide));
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
                return Results.Ok(new SubmitFlagResponse(true, true, existingSolve.IsGuided, 0, "Challenge already solved.", existingSolve.SolveMode));
            }

            var activeInstance = await db.LabInstances
                .Where(i => i.UserId == userId && i.ChallengeId == id && i.Status == InstanceStatus.Running)
                .OrderByDescending(i => i.CreatedAtUtc)
                .FirstOrDefaultAsync(ct);

            var correct = flagService.VerifyFlag(challenge, activeInstance, req.Flag);
            var revealedBefore = await db.WriteupReveals.AnyAsync(w => w.UserId == userId && w.ChallengeId == id, ct);
            var guideUsedBefore = await db.ChallengeGuideActivations.AnyAsync(g => g.UserId == userId && g.ChallengeId == id, ct);

            var unlockedCost = await db.HintUnlocks
                .Where(h => h.UserId == userId && h.ChallengeId == id)
                .SumAsync(h => h.CostPoints, ct);

            var awarded = correct ? Math.Max(10, challenge.Points - unlockedCost) : 0;
            var solveMode = !correct ? "independent" : revealedBefore ? "walkthrough" : guideUsedBefore ? "mindset" : "independent";
            var isGuided = correct && (revealedBefore || guideUsedBefore);

            db.Submissions.Add(new Submission
            {
                UserId = userId,
                ChallengeId = id,
                SubmittedFlagHash = flagService.HashFlag(req.Flag),
                IsCorrect = correct,
                IsGuided = isGuided,
                SolveMode = solveMode,
                PointsAwarded = awarded
            });
            await db.SaveChangesAsync(ct);

            var msg = !correct
                ? "Incorrect flag. Keep digging, toggle Guided Mindset Mode, or check a hint."
                : solveMode switch
                {
                    "walkthrough" => "Correct flag! Logged as a guided solve (walkthrough revealed).",
                    "mindset" => "Correct flag! Logged as a guided solve (mindset coaching).",
                    _ => "Correct flag! Independent solve recorded."
                };
            return Results.Ok(new SubmitFlagResponse(correct, false, isGuided, awarded, msg, solveMode));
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

        group.MapPost("/{id}/guide/enable", async (string id, HttpContext http, RangeDbContext db, CancellationToken ct) =>
        {
            var userId = http.User.GetUserId();
            var challenge = await db.Challenges.FirstOrDefaultAsync(c => c.Id == id, ct);
            if (challenge is null)
            {
                return Results.Problem(title: "Challenge not found", statusCode: 404);
            }

            var totalSteps = DeserializeGuidedSteps(challenge.GuidedStepsJson).Count;
            var activation = await db.ChallengeGuideActivations.FirstOrDefaultAsync(g => g.UserId == userId && g.ChallengeId == id, ct);
            if (activation is null)
            {
                activation = new ChallengeGuideActivation
                {
                    UserId = userId,
                    ChallengeId = id,
                    UnlockedSteps = totalSteps > 0 ? 1 : 0
                };
                db.ChallengeGuideActivations.Add(activation);
                await db.SaveChangesAsync(ct);
            }

            var isSolved = await db.Submissions.AnyAsync(s => s.UserId == userId && s.ChallengeId == id && s.IsCorrect, ct);
            return Results.Ok(BuildGuideState(challenge, activation, isSolved));
        }).RequireAuthorization();

        group.MapPost("/{id}/guide/next", async (string id, HttpContext http, RangeDbContext db, CancellationToken ct) =>
        {
            var userId = http.User.GetUserId();
            var challenge = await db.Challenges.FirstOrDefaultAsync(c => c.Id == id, ct);
            if (challenge is null)
            {
                return Results.Problem(title: "Challenge not found", statusCode: 404);
            }

            var totalSteps = DeserializeGuidedSteps(challenge.GuidedStepsJson).Count;
            var activation = await db.ChallengeGuideActivations.FirstOrDefaultAsync(g => g.UserId == userId && g.ChallengeId == id, ct);
            if (activation is null)
            {
                activation = new ChallengeGuideActivation
                {
                    UserId = userId,
                    ChallengeId = id,
                    UnlockedSteps = totalSteps > 0 ? 1 : 0
                };
                db.ChallengeGuideActivations.Add(activation);
            }
            else
            {
                activation.UnlockedSteps = Math.Min(totalSteps, Math.Max(1, activation.UnlockedSteps + 1));
                activation.UpdatedAtUtc = DateTimeOffset.UtcNow;
            }
            await db.SaveChangesAsync(ct);

            var isSolved = await db.Submissions.AnyAsync(s => s.UserId == userId && s.ChallengeId == id && s.IsCorrect, ct);
            return Results.Ok(BuildGuideState(challenge, activation, isSolved));
        }).RequireAuthorization();

        return app;
    }

    private static List<GuidedStepManifest> DeserializeGuidedSteps(string? json)
    {
        if (string.IsNullOrWhiteSpace(json))
        {
            return [];
        }
        try
        {
            return JsonSerializer.Deserialize<List<GuidedStepManifest>>(json, JsonOpts) ?? [];
        }
        catch
        {
            return [];
        }
    }

    private static ChallengeGuideStateDto BuildGuideState(
        Challenge challenge,
        ChallengeGuideActivation? activation,
        bool isSolved)
    {
        var raw = DeserializeGuidedSteps(challenge.GuidedStepsJson);
        var unlockedCount = isSolved
            ? raw.Count
            : Math.Clamp(activation?.UnlockedSteps ?? 0, 0, raw.Count);

        var stepDtos = raw.Select((step, idx) =>
        {
            var unlocked = isSolved || idx < unlockedCount;
            return new GuidedStepDto(
                step.Id,
                step.Phase,
                step.Title,
                unlocked,
                unlocked ? step.Prompt : null,
                unlocked ? step.SearchKeywords : [],
                unlocked ? step.CheckpointQuestion : null);
        }).ToList();

        return new ChallengeGuideStateDto(
            activation is not null,
            unlockedCount,
            raw.Count,
            stepDtos);
    }
}
