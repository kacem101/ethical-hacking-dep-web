using EthicalHacking.Core.Entities;
using EthicalHacking.Core.Interfaces;
using EthicalHacking.Core.Options;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

namespace EthicalHacking.Infrastructure.Persistence;

public sealed class SubnetPortAllocator(
    RangeDbContext db,
    IOptions<RangeOptions> rangeOptions) : ISubnetPortAllocator
{
    private readonly RangeOptions _opts = rangeOptions.Value;

    public async Task<PortLease> AllocateAsync(Guid instanceId, CancellationToken ct)
    {
        await using var tx = await db.Database.BeginTransactionAsync(ct);

        if (db.Database.IsNpgsql())
        {
            // Serialize lease allocation safely across PostgreSQL transactions.
            await db.Database.ExecuteSqlRawAsync("SELECT pg_advisory_xact_lock(7421901);", ct);
        }

        var usedSlots = await db.PortLeases.Select(l => l.SubnetSlot).ToHashSetAsync(ct);
        var usedPorts = await db.PortLeases.Select(l => l.HostPort).ToHashSetAsync(ct);

        var freeSlot = Enumerable.Range(0, 4096).FirstOrDefault(s => !usedSlots.Contains(s), -1);
        if (freeSlot < 0)
        {
            throw new InvalidOperationException("No free /29 lab subnet slots available in CIDR pool.");
        }

        var freePort = Enumerable.Range(_opts.PortPoolStart, _opts.PortPoolEnd - _opts.PortPoolStart + 1)
            .FirstOrDefault(p => !usedPorts.Contains(p), -1);
        if (freePort < 0)
        {
            throw new InvalidOperationException("No free host ports available in configured pool.");
        }

        var lease = new PortLease
        {
            InstanceId = instanceId,
            SubnetSlot = freeSlot,
            HostPort = freePort,
            AllocatedAtUtc = DateTimeOffset.UtcNow
        };

        db.PortLeases.Add(lease);
        await db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);

        return lease;
    }

    public async Task ReleaseAsync(Guid instanceId, CancellationToken ct)
    {
        var lease = await db.PortLeases.FirstOrDefaultAsync(l => l.InstanceId == instanceId, ct);
        if (lease is not null)
        {
            db.PortLeases.Remove(lease);
            await db.SaveChangesAsync(ct);
        }
    }
}
