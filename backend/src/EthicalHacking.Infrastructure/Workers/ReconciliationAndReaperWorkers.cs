using EthicalHacking.Core.Entities;
using EthicalHacking.Core.Interfaces;
using EthicalHacking.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace EthicalHacking.Infrastructure.Workers;

public sealed class StartupReconciliationService(
    IServiceProvider services,
    ILogger<StartupReconciliationService> logger) : IHostedService
{
    public async Task StartAsync(CancellationToken cancellationToken)
    {
        using var scope = services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<RangeDbContext>();
        var sync = scope.ServiceProvider.GetRequiredService<IContentSyncService>();
        var drivers = scope.ServiceProvider.GetServices<IOrchestratorDriver>().ToList();
        var router = scope.ServiceProvider.GetRequiredService<IRouteManager>();

        await db.Database.EnsureCreatedAsync(cancellationToken);
        await EnsureSchemaUpToDateAsync(db, cancellationToken);

        var syncReport = await sync.SyncFromDiskAsync(cancellationToken);
        logger.LogInformation(
            "Synced {Topics} topics, {Docs} docs, {Challenges} challenges ({Warnings} warnings).",
            syncReport.TopicsSynced, syncReport.DocsSynced, syncReport.ChallengesSynced, syncReport.Warnings.Count);

        // Reconcile orphaned live runtimes vs DB records.
        var activeInstances = await db.LabInstances
            .Where(i => i.Status == InstanceStatus.Running || i.Status == InstanceStatus.Starting)
            .ToListAsync(cancellationToken);

        var liveRefs = new HashSet<string>(StringComparer.Ordinal);
        foreach (var driver in drivers)
        {
            try
            {
                foreach (var r in await driver.ListManagedRefsAsync(cancellationToken))
                {
                    liveRefs.Add(r);
                }
            }
            catch (Exception ex)
            {
                logger.LogWarning(ex, "Driver {Driver} skipped during startup reconciliation.", driver.DriverType);
            }
        }

        foreach (var inst in activeInstances)
        {
            if (inst.ExpiresAtUtc <= DateTimeOffset.UtcNow || (!string.IsNullOrEmpty(inst.RuntimeRef) && !liveRefs.Contains(inst.RuntimeRef)))
            {
                inst.Status = InstanceStatus.Expired;
                inst.StoppedAtUtc = DateTimeOffset.UtcNow;
                await CleanDbLeaseAndRoutesAsync(db, inst.Id, cancellationToken);
            }
        }

        var trackedRefs = activeInstances
            .Where(i => i.Status == InstanceStatus.Running && !string.IsNullOrEmpty(i.RuntimeRef))
            .Select(i => i.RuntimeRef)
            .ToHashSet(StringComparer.Ordinal);

        foreach (var orphan in liveRefs.Where(r => !trackedRefs.Contains(r)))
        {
            var driver = orphan.StartsWith("k3s:", StringComparison.Ordinal)
                ? drivers.FirstOrDefault(d => d.DriverType == RuntimeDriverType.K3s)
                : drivers.FirstOrDefault(d => d.DriverType == RuntimeDriverType.Docker);
            if (driver is not null)
            {
                logger.LogInformation("Cleaning orphan lab runtime {Ref}.", orphan);
                await driver.CleanupOrphanRefAsync(orphan, cancellationToken);
            }
        }

        await db.SaveChangesAsync(cancellationToken);

        var desiredRoutes = await db.RouteRecords
            .Select(r => new RouteTarget(r.RouteId, r.HostHeader, r.UpstreamDial, r.PreserveHost))
            .ToListAsync(cancellationToken);
        await router.ReconcileRoutesAsync(desiredRoutes, cancellationToken);
    }

    public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;

    private static async Task CleanDbLeaseAndRoutesAsync(RangeDbContext db, Guid instanceId, CancellationToken ct)
    {
        var lease = await db.PortLeases.FirstOrDefaultAsync(l => l.InstanceId == instanceId, ct);
        if (lease is not null) db.PortLeases.Remove(lease);

        var routes = await db.RouteRecords.Where(r => r.InstanceId == instanceId).ToListAsync(ct);
        db.RouteRecords.RemoveRange(routes);
    }

    private static async Task EnsureSchemaUpToDateAsync(RangeDbContext db, CancellationToken ct)
    {
        if (!db.Database.IsNpgsql())
        {
            return;
        }

        const string ddl = """
            ALTER TABLE "Challenges" ADD COLUMN IF NOT EXISTS "GuidedStepsJson" text NOT NULL DEFAULT '[]';
            ALTER TABLE "Submissions" ADD COLUMN IF NOT EXISTS "SolveMode" text NOT NULL DEFAULT 'independent';
            CREATE TABLE IF NOT EXISTS "ChallengeGuideActivations" (
                "Id" uuid NOT NULL PRIMARY KEY,
                "UserId" uuid NOT NULL,
                "ChallengeId" text NOT NULL,
                "UnlockedSteps" integer NOT NULL DEFAULT 1,
                "ActivatedAtUtc" timestamp with time zone NOT NULL,
                "UpdatedAtUtc" timestamp with time zone NOT NULL
            );
            CREATE UNIQUE INDEX IF NOT EXISTS "IX_ChallengeGuideActivations_UserId_ChallengeId"
                ON "ChallengeGuideActivations" ("UserId", "ChallengeId");
            """;
        await db.Database.ExecuteSqlRawAsync(ddl, ct);
    }
}

public sealed class InstanceReaperWorker(
    IServiceProvider services,
    ILogger<InstanceReaperWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        using var timer = new PeriodicTimer(TimeSpan.FromSeconds(30));
        while (await timer.WaitForNextTickAsync(stoppingToken))
        {
            try
            {
                await RunTickAsync(stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                logger.LogError(ex, "Error in 30s reaper & Caddy route reconciliation tick.");
            }
        }
    }

    public async Task RunTickAsync(CancellationToken ct)
    {
        using var scope = services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<RangeDbContext>();
        var drivers = scope.ServiceProvider.GetServices<IOrchestratorDriver>().ToDictionary(d => d.DriverType);
        var router = scope.ServiceProvider.GetRequiredService<IRouteManager>();
        var allocator = scope.ServiceProvider.GetRequiredService<ISubnetPortAllocator>();
        var eventBus = scope.ServiceProvider.GetRequiredService<IInstanceEventBus>();

        var now = DateTimeOffset.UtcNow;
        var expired = await db.LabInstances
            .Where(i => (i.Status == InstanceStatus.Running || i.Status == InstanceStatus.Starting) && i.ExpiresAtUtc <= now)
            .ToListAsync(ct);

        foreach (var inst in expired)
        {
            logger.LogInformation("Reaping expired lab instance {ShortId} ({Challenge}).", inst.ShortId, inst.ChallengeId);
            if (drivers.TryGetValue(inst.Driver, out var driver))
            {
                try { await driver.StopAsync(inst, ct); } catch (Exception ex) { logger.LogWarning(ex, "Driver stop error for {ShortId}", inst.ShortId); }
            }

            inst.Status = InstanceStatus.Expired;
            inst.StoppedAtUtc = now;
            await allocator.ReleaseAsync(inst.Id, ct);

            var routes = await db.RouteRecords.Where(r => r.InstanceId == inst.Id).ToListAsync(ct);
            db.RouteRecords.RemoveRange(routes);

            eventBus.Publish(inst.Id, new InstanceEventMessage("expired", "Lab TTL expired and container/namespace was reaped.", "expired", now));
        }

        if (expired.Count > 0)
        {
            await db.SaveChangesAsync(ct);
        }

        // Always reconcile Caddy routes every 30s so Caddy container restarts recover automatically.
        var desiredRoutes = await db.RouteRecords
            .Select(r => new RouteTarget(r.RouteId, r.HostHeader, r.UpstreamDial, r.PreserveHost))
            .ToListAsync(ct);
        await router.ReconcileRoutesAsync(desiredRoutes, ct);
    }
}
