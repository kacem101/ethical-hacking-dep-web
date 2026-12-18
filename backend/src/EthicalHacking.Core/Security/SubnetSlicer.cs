using System.Net;

namespace EthicalHacking.Core.Security;

public sealed record SubnetPair(string EdgeCidr, string EdgeGateway, string InternalCidr, string InternalGateway);

public static class SubnetSlicer
{
    // Slices a /16 base network (e.g. 10.200.0.0/16) into deterministic /29 pairs.
    // Each slot consumes two /29 blocks (16 IPs total): slots 0..4095 are valid inside a /16.
    public static SubnetPair SliceForSlot(string baseCidr, int slot)
    {
        if (slot is < 0 or > 4095)
        {
            throw new ArgumentOutOfRangeException(nameof(slot), slot, "Subnet slot must be between 0 and 4095.");
        }

        var parts = baseCidr.Split('/');
        if (parts.Length != 2 || !IPAddress.TryParse(parts[0], out var baseIp) || parts[1] != "16")
        {
            throw new ArgumentException($"Expected a /16 IPv4 base CIDR, got '{baseCidr}'.", nameof(baseCidr));
        }

        var bytes = baseIp.GetAddressBytes();
        if (bytes.Length != 4)
        {
            throw new ArgumentException("Only IPv4 base CIDR is supported.", nameof(baseCidr));
        }

        var offset = slot * 16;
        var edgeOffset = offset;
        var internalOffset = offset + 8;

        var edgeCidr = $"{bytes[0]}.{bytes[1]}.{(edgeOffset >> 8) & 0xFF}.{edgeOffset & 0xFF}/29";
        var edgeGw = $"{bytes[0]}.{bytes[1]}.{(edgeOffset >> 8) & 0xFF}.{(edgeOffset & 0xFF) + 1}";
        var internalCidr = $"{bytes[0]}.{bytes[1]}.{(internalOffset >> 8) & 0xFF}.{internalOffset & 0xFF}/29";
        var internalGw = $"{bytes[0]}.{bytes[1]}.{(internalOffset >> 8) & 0xFF}.{(internalOffset & 0xFF) + 1}";

        return new SubnetPair(edgeCidr, edgeGw, internalCidr, internalGw);
    }
}
