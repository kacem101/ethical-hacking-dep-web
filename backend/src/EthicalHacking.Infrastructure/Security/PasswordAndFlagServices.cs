using System.Security.Cryptography;
using System.Text;
using EthicalHacking.Core.Entities;
using EthicalHacking.Core.Interfaces;
using EthicalHacking.Core.Options;
using Konscious.Security.Cryptography;
using Microsoft.Extensions.Options;

namespace EthicalHacking.Infrastructure.Security;

public interface IPasswordHasher
{
    string Hash(string password);
    bool Verify(string password, string encodedHash);
}

public sealed class Argon2PasswordHasher : IPasswordHasher
{
    private const int SaltBytes = 16;
    private const int HashBytes = 32;
    private const int Iterations = 3;
    private const int MemoryKb = 32768; // 32 MiB
    private const int Parallelism = 2;

    public string Hash(string password)
    {
        var salt = RandomNumberGenerator.GetBytes(SaltBytes);
        var digest = Derive(password, salt);
        return $"argon2id${Iterations}${MemoryKb}${Parallelism}${Convert.ToBase64String(salt)}${Convert.ToBase64String(digest)}";
    }

    public bool Verify(string password, string encodedHash)
    {
        var parts = encodedHash.Split('$');
        if (parts.Length != 6 || parts[0] != "argon2id")
        {
            return false;
        }

        if (!int.TryParse(parts[1], out var iter) ||
            !int.TryParse(parts[2], out var mem) ||
            !int.TryParse(parts[3], out var par))
        {
            return false;
        }

        var salt = Convert.FromBase64String(parts[4]);
        var expected = Convert.FromBase64String(parts[5]);
        using var argon2 = new Argon2id(Encoding.UTF8.GetBytes(password))
        {
            Salt = salt,
            Iterations = iter,
            MemorySize = mem,
            DegreeOfParallelism = par
        };
        var actual = argon2.GetBytes(expected.Length);
        return CryptographicOperations.FixedTimeEquals(actual, expected);
    }

    private static byte[] Derive(string password, byte[] salt)
    {
        using var argon2 = new Argon2id(Encoding.UTF8.GetBytes(password))
        {
            Salt = salt,
            Iterations = Iterations,
            MemorySize = MemoryKb,
            DegreeOfParallelism = Parallelism
        };
        return argon2.GetBytes(HashBytes);
    }
}

public sealed class FlagService(IOptions<RangeOptions> options) : IFlagService
{
    private readonly byte[] _secretKey = Encoding.UTF8.GetBytes(options.Value.FlagHmacSecret);

    public string GenerateInstanceFlag(Guid userId, string challengeId, Guid instanceId)
    {
        var payload = $"{userId:N}:{challengeId}:{instanceId:N}";
        using var hmac = new HMACSHA256(_secretKey);
        var mac = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
        var shortHex = Convert.ToHexString(mac[..8]).ToLowerInvariant();
        var cleanSlug = new string(challengeId.Where(c => char.IsLetterOrDigit(c) || c == '-').Take(24).ToArray());
        return $"EH{{{cleanSlug}_{shortHex}}}";
    }

    public string HashFlag(string flag)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(flag.Trim()));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    public bool VerifyFlag(Challenge challenge, LabInstance? activeInstance, string submittedFlag)
    {
        var clean = submittedFlag.Trim();
        if (string.IsNullOrEmpty(clean))
        {
            return false;
        }

        if (challenge.FlagMode == FlagMode.StaticHash)
        {
            if (string.IsNullOrWhiteSpace(challenge.StaticFlagSha256))
            {
                return false;
            }
            var submittedHash = Encoding.UTF8.GetBytes(HashFlag(clean));
            var expectedHash = Encoding.UTF8.GetBytes(challenge.StaticFlagSha256.Trim().ToLowerInvariant());
            return submittedHash.Length == expectedHash.Length &&
                   CryptographicOperations.FixedTimeEquals(submittedHash, expectedHash);
        }

        if (activeInstance is null || string.IsNullOrEmpty(activeInstance.FlagSecretToken))
        {
            return false;
        }

        var expectedBytes = Encoding.UTF8.GetBytes(activeInstance.FlagSecretToken);
        var actualBytes = Encoding.UTF8.GetBytes(clean);
        return expectedBytes.Length == actualBytes.Length &&
               CryptographicOperations.FixedTimeEquals(expectedBytes, actualBytes);
    }
}
