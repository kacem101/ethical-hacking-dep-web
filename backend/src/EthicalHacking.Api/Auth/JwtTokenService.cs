using System.Security.Claims;
using System.Text;
using EthicalHacking.Core.Entities;
using EthicalHacking.Core.Options;
using Microsoft.Extensions.Options;
using Microsoft.IdentityModel.JsonWebTokens;
using Microsoft.IdentityModel.Tokens;

namespace EthicalHacking.Api.Auth;

public sealed class JwtTokenService(IOptions<JwtOptions> jwtOptions)
{
    public const string CookieName = "eh_token";
    private readonly JwtOptions _opts = jwtOptions.Value;

    public string CreateToken(User user)
    {
        var keyBytes = Encoding.UTF8.GetBytes(_opts.SigningKey.PadRight(32, '0'));
        var creds = new SigningCredentials(new SymmetricSecurityKey(keyBytes), SecurityAlgorithms.HmacSha256);

        var descriptor = new SecurityTokenDescriptor
        {
            Issuer = _opts.Issuer,
            Audience = _opts.Audience,
            Expires = DateTime.UtcNow.AddHours(_opts.AccessTokenHours),
            SigningCredentials = creds,
            Claims = new Dictionary<string, object>
            {
                ["sub"] = user.Id.ToString(),
                ["name"] = user.Username,
                ["role"] = user.Role.ToString()
            }
        };

        return new JsonWebTokenHandler().CreateToken(descriptor);
    }
}

public static class ClaimsPrincipalExtensions
{
    public static Guid GetUserId(this ClaimsPrincipal principal)
    {
        var raw = principal.FindFirstValue("sub")
                  ?? principal.FindFirstValue(ClaimTypes.NameIdentifier)
                  ?? throw new UnauthorizedAccessException("Missing authenticated user identifier.");
        return Guid.Parse(raw);
    }

    public static bool IsAdmin(this ClaimsPrincipal principal) =>
        principal.IsInRole(nameof(UserRole.Admin));
}
