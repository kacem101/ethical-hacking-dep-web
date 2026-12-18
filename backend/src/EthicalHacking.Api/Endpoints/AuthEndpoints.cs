using EthicalHacking.Api.Auth;
using EthicalHacking.Api.Contracts;
using EthicalHacking.Core.Entities;
using EthicalHacking.Infrastructure.Persistence;
using EthicalHacking.Infrastructure.Security;
using Microsoft.EntityFrameworkCore;

namespace EthicalHacking.Api.Endpoints;

public static class AuthEndpoints
{
    public static IEndpointRouteBuilder MapAuthEndpoints(this IEndpointRouteBuilder app)
    {
        var group = app.MapGroup("/api/v1/auth").WithTags("Auth");

        group.MapPost("/register", async (
            RegisterRequest req,
            RangeDbContext db,
            IPasswordHasher hasher,
            JwtTokenService tokens,
            HttpContext http,
            CancellationToken ct) =>
        {
            var username = req.Username.Trim();
            var email = req.Email.Trim().ToLowerInvariant();
            if (username.Length < 3 || req.Password.Length < 8 || !email.Contains('@'))
            {
                return Results.Problem(
                    title: "Invalid registration input",
                    detail: "Username (>=3 chars), valid email, and password (>=8 chars) are required.",
                    statusCode: StatusCodes.Status400BadRequest);
            }

            if (await db.Users.AnyAsync(u => u.Username == username || u.Email == email, ct))
            {
                return Results.Problem(
                    title: "Account already exists",
                    detail: "Username or email is already registered.",
                    statusCode: StatusCodes.Status409Conflict);
            }

            // Bootstrap first account as Admin so Day-1 setup has zero hardcoded default passwords.
            var isFirstUser = !await db.Users.AnyAsync(ct);
            var user = new User
            {
                Username = username,
                Email = email,
                PasswordHash = hasher.Hash(req.Password),
                GitHubHandle = string.IsNullOrWhiteSpace(req.GitHubHandle) ? null : req.GitHubHandle.Trim().TrimStart('@'),
                Role = isFirstUser ? UserRole.Admin : UserRole.Member
            };

            db.Users.Add(user);
            db.AuditEvents.Add(new AuditEvent
            {
                ActorUserId = user.Id,
                Action = "auth.register",
                Target = user.Username,
                MetadataJson = $"{{\"role\":\"{user.Role}\"}}"
            });
            await db.SaveChangesAsync(ct);

            var jwt = tokens.CreateToken(user);
            AppendCookie(http, jwt);
            return Results.Created($"/api/v1/auth/me", new AuthResponse(ToUserDto(user), jwt));
        }).RequireRateLimiting("auth");

        group.MapPost("/login", async (
            LoginRequest req,
            RangeDbContext db,
            IPasswordHasher hasher,
            JwtTokenService tokens,
            HttpContext http,
            CancellationToken ct) =>
        {
            var key = req.UsernameOrEmail.Trim();
            var user = await db.Users.FirstOrDefaultAsync(
                u => u.Username == key || u.Email == key.ToLowerInvariant(), ct);

            if (user is null || !hasher.Verify(req.Password, user.PasswordHash))
            {
                return Results.Problem(
                    title: "Invalid credentials",
                    detail: "Username/email or password is incorrect.",
                    statusCode: StatusCodes.Status401Unauthorized);
            }

            var jwt = tokens.CreateToken(user);
            AppendCookie(http, jwt);
            return Results.Ok(new AuthResponse(ToUserDto(user), jwt));
        }).RequireRateLimiting("auth");

        group.MapPost("/logout", (HttpContext http) =>
        {
            http.Response.Cookies.Delete(JwtTokenService.CookieName);
            return Results.NoContent();
        });

        group.MapGet("/me", async (HttpContext http, RangeDbContext db, CancellationToken ct) =>
        {
            var userId = http.User.GetUserId();
            var user = await db.Users.FirstOrDefaultAsync(u => u.Id == userId, ct);
            return user is null ? Results.NotFound() : Results.Ok(ToUserDto(user));
        }).RequireAuthorization();

        return app;
    }

    private static void AppendCookie(HttpContext http, string jwt)
    {
        http.Response.Cookies.Append(JwtTokenService.CookieName, jwt, new CookieOptions
        {
            HttpOnly = true,
            SameSite = SameSiteMode.Lax,
            Secure = http.Request.IsHttps,
            Expires = DateTimeOffset.UtcNow.AddHours(24)
        });
    }

    private static UserResponse ToUserDto(User u) =>
        new(u.Id, u.Username, u.Email, u.GitHubHandle, u.Role.ToString().ToLowerInvariant(), u.CreatedAtUtc);
}
