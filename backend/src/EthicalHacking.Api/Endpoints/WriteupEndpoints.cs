using EthicalHacking.Api.Auth;
using EthicalHacking.Api.Contracts;
using EthicalHacking.Core.Entities;
using EthicalHacking.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace EthicalHacking.Api.Endpoints;

public static class WriteupEndpoints
{
    public static IEndpointRouteBuilder MapWriteupEndpoints(this IEndpointRouteBuilder app)
    {
        var group = app.MapGroup("/api/v1/challenges/{id}").WithTags("Writeups");

        // Learning-first writeup access: returns official in-repo WRITEUP.md cleanly.
        // When reveal=true is passed (or POST /writeup/reveal), logs reveal for Guided vs Independent telemetry.
        group.MapGet("/writeup", async (
            string id,
            bool? reveal,
            HttpContext http,
            RangeDbContext db,
            CancellationToken ct) =>
        {
            var challenge = await db.Challenges.FirstOrDefaultAsync(c => c.Id == id, ct);
            if (challenge is null)
            {
                return Results.Problem(title: "Challenge not found", statusCode: 404);
            }

            DateTimeOffset? revealedAt = null;
            var revealedBeforeSolve = false;

            if (http.User.Identity?.IsAuthenticated == true)
            {
                var userId = http.User.GetUserId();
                var solved = await db.Submissions.AnyAsync(s => s.UserId == userId && s.ChallengeId == id && s.IsCorrect, ct);
                var existing = await db.WriteupReveals.FirstOrDefaultAsync(w => w.UserId == userId && w.ChallengeId == id, ct);

                if (existing is null && reveal == true)
                {
                    existing = new WriteupReveal
                    {
                        UserId = userId,
                        ChallengeId = id,
                        RevealedAtUtc = DateTimeOffset.UtcNow
                    };
                    db.WriteupReveals.Add(existing);
                    await db.SaveChangesAsync(ct);
                }

                revealedAt = existing?.RevealedAtUtc;
                revealedBeforeSolve = existing is not null && !solved;
            }

            return Results.Ok(new WriteupResponse(
                challenge.Id,
                challenge.Title,
                challenge.WriteupMarkdown,
                revealedBeforeSolve,
                revealedAt));
        });

        group.MapPost("/writeup/reveal", async (string id, HttpContext http, RangeDbContext db, CancellationToken ct) =>
        {
            var userId = http.User.GetUserId();
            var challenge = await db.Challenges.FirstOrDefaultAsync(c => c.Id == id, ct);
            if (challenge is null)
            {
                return Results.Problem(title: "Challenge not found", statusCode: 404);
            }

            var solved = await db.Submissions.AnyAsync(s => s.UserId == userId && s.ChallengeId == id && s.IsCorrect, ct);
            var existing = await db.WriteupReveals.FirstOrDefaultAsync(w => w.UserId == userId && w.ChallengeId == id, ct);
            if (existing is null)
            {
                existing = new WriteupReveal { UserId = userId, ChallengeId = id };
                db.WriteupReveals.Add(existing);
                await db.SaveChangesAsync(ct);
            }

            return Results.Ok(new WriteupResponse(
                challenge.Id,
                challenge.Title,
                challenge.WriteupMarkdown,
                !solved,
                existing.RevealedAtUtc));
        }).RequireAuthorization();

        group.MapGet("/notes", async (string id, int? limit, RangeDbContext db, CancellationToken ct) =>
        {
            var bounded = Math.Clamp(limit ?? 50, 1, 100);
            var notes = await db.StudyNotes
                .Where(n => n.ChallengeId == id)
                .OrderByDescending(n => n.CreatedAtUtc)
                .Take(bounded)
                .Select(n => new StudyNoteDto(n.Id, n.AuthorUsername, n.Title, n.MarkdownBody, n.CreatedAtUtc))
                .ToListAsync(ct);
            return Results.Ok(notes);
        });

        group.MapPost("/notes", async (
            string id,
            CreateStudyNoteRequest req,
            HttpContext http,
            RangeDbContext db,
            CancellationToken ct) =>
        {
            if (string.IsNullOrWhiteSpace(req.Title) || string.IsNullOrWhiteSpace(req.MarkdownBody))
            {
                return Results.Problem(title: "Invalid study note", detail: "Title and MarkdownBody are required.", statusCode: 400);
            }
            if (!await db.Challenges.AnyAsync(c => c.Id == id, ct))
            {
                return Results.Problem(title: "Challenge not found", statusCode: 404);
            }

            var userId = http.User.GetUserId();
            var username = http.User.Identity?.Name ?? "member";
            var note = new StudyNote
            {
                UserId = userId,
                AuthorUsername = username,
                ChallengeId = id,
                Title = req.Title.Trim(),
                MarkdownBody = req.MarkdownBody.Trim()
            };
            db.StudyNotes.Add(note);
            await db.SaveChangesAsync(ct);

            return Results.Created($"/api/v1/challenges/{id}/notes",
                new StudyNoteDto(note.Id, note.AuthorUsername, note.Title, note.MarkdownBody, note.CreatedAtUtc));
        }).RequireAuthorization();

        return app;
    }
}
