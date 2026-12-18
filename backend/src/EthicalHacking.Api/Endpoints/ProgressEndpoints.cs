using EthicalHacking.Api.Auth;
using EthicalHacking.Api.Contracts;
using EthicalHacking.Core.Entities;
using EthicalHacking.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace EthicalHacking.Api.Endpoints;

public static class ProgressEndpoints
{
    public static IEndpointRouteBuilder MapProgressEndpoints(this IEndpointRouteBuilder app)
    {
        var group = app.MapGroup("/api/v1/progress").WithTags("Progress");

        group.MapGet("/me", async (HttpContext http, RangeDbContext db, CancellationToken ct) =>
        {
            var userId = http.User.GetUserId();
            var user = await db.Users.FirstOrDefaultAsync(u => u.Id == userId, ct);
            if (user is null) return Results.NotFound();

            var challenges = await db.Challenges.ToListAsync(ct);
            var solves = await db.Submissions
                .Where(s => s.UserId == userId && s.IsCorrect)
                .OrderByDescending(s => s.SubmittedAtUtc)
                .ToListAsync(ct);

            var solveMap = solves.ToDictionary(s => s.ChallengeId);
            var docsCompleted = await db.DocProgress.CountAsync(d => d.UserId == userId, ct);
            var totalDocs = await db.DocModules.CountAsync(ct);

            var contributedCount = challenges.Count(c =>
                TopicEndpoints.DeserializeAuthors(c.AuthorsJson).Any(a =>
                    string.Equals(a.Name, user.Username, StringComparison.OrdinalIgnoreCase) ||
                    (!string.IsNullOrEmpty(user.GitHubHandle) &&
                     string.Equals(a.Github?.TrimStart('@'), user.GitHubHandle, StringComparison.OrdinalIgnoreCase))));

            var pillars = Enum.GetValues<Pillar>().Select(p =>
            {
                var pChals = challenges.Where(c => c.Pillar == p).ToList();
                var pSolves = pChals.Where(c => solveMap.ContainsKey(c.Id)).ToList();
                var earned = pSolves.Sum(c => solveMap[c.Id].PointsAwarded);
                return new PillarScoreDto(
                    p.ToString().ToLowerInvariant(),
                    earned,
                    pChals.Sum(c => c.Points),
                    pSolves.Count,
                    pChals.Count);
            }).ToList();

            var tagStats = new Dictionary<string, (int Solved, int Total)>(StringComparer.OrdinalIgnoreCase);
            foreach (var c in challenges)
            {
                var isSolved = solveMap.ContainsKey(c.Id);
                foreach (var tag in TopicEndpoints.DeserializeList(c.TagsJson))
                {
                    var curr = tagStats.GetValueOrDefault(tag);
                    tagStats[tag] = (curr.Solved + (isSolved ? 1 : 0), curr.Total + 1);
                }
            }

            var tagMastery = tagStats
                .OrderByDescending(kv => kv.Value.Total)
                .ThenBy(kv => kv.Key)
                .Select(kv => new TagMasteryDto(
                    kv.Key,
                    kv.Value.Solved,
                    kv.Value.Total,
                    kv.Value.Total == 0 ? 0 : (int)Math.Round(100.0 * kv.Value.Solved / kv.Value.Total)))
                .ToList();

            var challengeTitleMap = challenges.ToDictionary(c => c.Id);
            var recent = solves.Take(15).Select(s =>
            {
                challengeTitleMap.TryGetValue(s.ChallengeId, out var c);
                return new RecentSolveDto(
                    s.ChallengeId,
                    c?.Title ?? s.ChallengeId,
                    c?.Pillar.ToString().ToLowerInvariant() ?? "web",
                    s.PointsAwarded,
                    s.IsGuided,
                    s.SubmittedAtUtc);
            }).ToList();

            return Results.Ok(new UserProgressDto(
                solves.Sum(s => s.PointsAwarded),
                solves.Count(s => !s.IsGuided),
                solves.Count(s => s.IsGuided),
                docsCompleted,
                totalDocs,
                contributedCount,
                pillars,
                tagMastery,
                recent));
        }).RequireAuthorization();

        group.MapGet("/leaderboard", async (int? limit, RangeDbContext db, CancellationToken ct) =>
        {
            var bounded = Math.Clamp(limit ?? 25, 1, 100);
            var users = await db.Users.ToListAsync(ct);
            var correctSubs = await db.Submissions.Where(s => s.IsCorrect).ToListAsync(ct);

            var grouped = correctSubs
                .GroupBy(s => s.UserId)
                .ToDictionary(g => g.Key, g => g.ToList());

            var board = users
                .Select(u =>
                {
                    var list = grouped.GetValueOrDefault(u.Id) ?? [];
                    return new
                    {
                        u.Username,
                        TotalPoints = list.Sum(s => s.PointsAwarded),
                        Independent = list.Count(s => !s.IsGuided),
                        Guided = list.Count(s => s.IsGuided)
                    };
                })
                .OrderByDescending(x => x.TotalPoints)
                .ThenByDescending(x => x.Independent)
                .ThenBy(x => x.Username)
                .Take(bounded)
                .Select((x, idx) => new LeaderboardEntryDto(idx + 1, x.Username, x.TotalPoints, x.Independent, x.Guided))
                .ToList();

            return Results.Ok(board);
        });

        return app;
    }
}
