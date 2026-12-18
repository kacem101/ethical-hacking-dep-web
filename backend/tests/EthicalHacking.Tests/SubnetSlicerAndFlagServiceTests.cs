using EthicalHacking.Core.Entities;
using EthicalHacking.Core.Options;
using EthicalHacking.Core.Security;
using EthicalHacking.Infrastructure.Security;
using Microsoft.Extensions.Options;
using Xunit;

namespace EthicalHacking.Tests;

public sealed class SubnetSlicerAndFlagServiceTests
{
    [Fact]
    public void Slices_NonOverlapping_Subnets_Across_50_Slots()
    {
        var seenCidrs = new HashSet<string>(StringComparer.Ordinal);
        for (var slot = 0; slot < 50; slot++)
        {
            var pair = SubnetSlicer.SliceForSlot("10.200.0.0/16", slot);
            Assert.EndsWith("/29", pair.EdgeCidr);
            Assert.EndsWith("/29", pair.InternalCidr);
            Assert.True(seenCidrs.Add(pair.EdgeCidr), $"Duplicate edge CIDR at slot {slot}");
            Assert.True(seenCidrs.Add(pair.InternalCidr), $"Duplicate internal CIDR at slot {slot}");
        }
    }

    [Fact]
    public void Generates_And_Verifies_Dynamic_Instance_Flag()
    {
        var svc = new FlagService(Options.Create(new RangeOptions { FlagHmacSecret = "unit_test_secret_32_bytes_minimum" }));
        var userId = Guid.NewGuid();
        var instId = Guid.NewGuid();
        var chal = new Challenge
        {
            Id = "ssrf-imds-loot",
            TopicId = "04-cloud",
            Title = "SSRF Loot",
            Summary = "Test",
            FlagMode = FlagMode.DynamicFile,
            ManifestYaml = "",
            ContentDir = "",
            WriteupMarkdown = "",
            VerifyScriptPath = ""
        };
        var inst = new LabInstance
        {
            Id = instId,
            ShortId = "abcd1234",
            UserId = userId,
            ChallengeId = chal.Id,
            FlagSecretToken = svc.GenerateInstanceFlag(userId, chal.Id, instId)
        };

        Assert.StartsWith("EH{ssrf-imds-loot_", inst.FlagSecretToken);
        Assert.True(svc.VerifyFlag(chal, inst, inst.FlagSecretToken));
        Assert.False(svc.VerifyFlag(chal, inst, "EH{wrong_flag}"));
    }
}
