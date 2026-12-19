using System.Net.ServerSentEvents;
using System.Runtime.CompilerServices;
using System.Security.Cryptography;
using EthicalHacking.Api.Auth;
using EthicalHacking.Api.Contracts;
using EthicalHacking.Core.Entities;
using EthicalHacking.Core.Interfaces;
using EthicalHacking.Core.Manifests;
using EthicalHacking.Core.Options;
using EthicalHacking.Core.Security;
using EthicalHacking.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

namespace EthicalHacking.Api.Endpoints;

public static class InstanceEndpoints
{
    public static IEndpointRouteBuilder MapInstanceEndpoints(this IEndpointRouteBuilder app)
    {
        var group = app.MapGroup("/api/v1").WithTags("Instances").RequireAuthorization();

        group.MapGet("/instances", async (
            bool? includeInactive,
            HttpContext http,
            RangeDbContext db,
            IOptions<RangeOptions> rangeOpts,
            CancellationToken ct) =>
        {
            var userId = http.User.GetUserId();
            var showAll = includeInactive == true;

            var rows = await (
                from i in db.LabInstances
                join c in db.Challenges on i.ChallengeId equals c.Id into cj
                from c in cj.DefaultIfEmpty()
                where i.UserId == userId &&
                      (showAll || i.Status == InstanceStatus.Running || i.Status == InstanceStatus.Starting)
                orderby i.CreatedAtUtc descending
                select new
                {
                    Instance = i,
                    ChallengeTitle = c != null ? c.Title : i.ChallengeId,
                    TopicId = c != null ? c.TopicId : "",
                    Pillar = c != null ? c.Pillar.ToString().ToLowerInvariant() : "web"
                })
                .Take(showAll ? 25 : 20)
                .ToListAsync(ct);

            var dtos = rows.Select(r => new UserLabInstanceDto(
                r.Instance.Id,
                r.Instance.ShortId,
                r.Instance.ChallengeId,
                r.ChallengeTitle,
                r.TopicId,
                r.Pillar,
                r.Instance.Driver.ToString().ToLowerInvariant(),
                r.Instance.Protocol,
                r.Instance.AccessUrl,
                r.Instance.HostHeader,
                r.Instance.Status.ToString().ToLowerInvariant(),
                r.Instance.ErrorDetail,
                r.Instance.CreatedAtUtc,
                r.Instance.ExpiresAtUtc)).ToList();

            var activeCount = dtos.Count(d => d.Status is "running" or "starting");
            return Results.Ok(new UserInstancesResponse(activeCount, rangeOpts.Value.MaxActiveInstancesPerUser, dtos));
        });

        group.MapPost("/challenges/{challengeId}/instances", async (
            string challengeId,
            HttpContext http,
            RangeDbContext db,
            IEnumerable<IOrchestratorDriver> drivers,
            ISubnetPortAllocator allocator,
            IRouteManager router,
            IFlagService flagService,
            IInstanceEventBus eventBus,
            IOptions<RangeOptions> rangeOpts,
            CancellationToken ct) =>
        {
            var opts = rangeOpts.Value;
            var userId = http.User.GetUserId();
            var challenge = await db.Challenges.FirstOrDefaultAsync(c => c.Id == challengeId, ct);
            if (challenge is null)
            {
                return Results.Problem(title: "Challenge not found", statusCode: 404);
            }

            // Return existing active instance for same user + challenge if present.
            var existing = await db.LabInstances.FirstOrDefaultAsync(
                i => i.UserId == userId && i.ChallengeId == challengeId &&
                     (i.Status == InstanceStatus.Running || i.Status == InstanceStatus.Starting), ct);
            if (existing is not null)
            {
                return Results.Ok(ToDto(existing));
            }

            var userActiveCount = await db.LabInstances.CountAsync(
                i => i.UserId == userId && (i.Status == InstanceStatus.Running || i.Status == InstanceStatus.Starting), ct);
            if (userActiveCount >= opts.MaxActiveInstancesPerUser)
            {
                return Results.Problem(
                    title: "Instance quota reached",
                    detail: $"Maximum {opts.MaxActiveInstancesPerUser} concurrent labs allowed per user. Stop an active lab first.",
                    statusCode: StatusCodes.Status409Conflict);
            }

            var totalActive = await db.LabInstances.CountAsync(
                i => i.Status == InstanceStatus.Running || i.Status == InstanceStatus.Starting, ct);
            if (totalActive >= opts.MaxTotalActiveLabs)
            {
                return Results.Problem(
                    title: "Range capacity reached",
                    detail: $"Active node limit ({opts.MaxTotalActiveLabs}) reached. Try again after an expired lab is reaped.",
                    statusCode: StatusCodes.Status429TooManyRequests);
            }

            var driver = drivers.FirstOrDefault(d => d.DriverType == challenge.Driver);
            if (driver is null)
            {
                return Results.Problem(title: "Runtime driver unavailable", statusCode: 503);
            }

            var manifest = ManifestSafetyValidator.ValidateChallengeYaml(
                challenge.ManifestYaml,
                requireDigestImages: !opts.AllowLocalBuild);

            var instanceId = Guid.NewGuid();
            var shortId = Convert.ToHexString(RandomNumberGenerator.GetBytes(4)).ToLowerInvariant();
            var ttl = Math.Clamp(challenge.TtlMinutes, 10, 180);
            var dynamicFlag = challenge.FlagMode == FlagMode.StaticHash
                ? null
                : flagService.GenerateInstanceFlag(userId, challenge.Id, instanceId);

            var instance = new LabInstance
            {
                Id = instanceId,
                ShortId = shortId,
                UserId = userId,
                ChallengeId = challenge.Id,
                Driver = challenge.Driver,
                Protocol = challenge.Protocol,
                FlagSecretToken = dynamicFlag,
                Status = InstanceStatus.Starting,
                CreatedAtUtc = DateTimeOffset.UtcNow,
                ExpiresAtUtc = DateTimeOffset.UtcNow.AddMinutes(ttl)
            };

            db.LabInstances.Add(instance);
            await db.SaveChangesAsync(ct);

            PortLease? lease = null;
            try
            {
                eventBus.Publish(instance.Id, new InstanceEventMessage("status", "Allocating isolated subnet and port lease...", "starting", DateTimeOffset.UtcNow));
                lease = await allocator.AllocateAsync(instance.Id, ct);

                eventBus.Publish(instance.Id, new InstanceEventMessage("status", $"Provisioning {challenge.Driver} environment...", "starting", DateTimeOffset.UtcNow));
                var launch = await driver.StartAsync(instance, challenge, manifest, lease, dynamicFlag, ct);

                instance.RuntimeRef = launch.RuntimeRef;
                instance.UpstreamTarget = launch.UpstreamTarget;
                instance.HostHeader = launch.HostHeader;
                instance.AccessUrl = launch.AccessUrl;
                instance.Status = InstanceStatus.Running;

                if (instance.Protocol.Equals("http", StringComparison.OrdinalIgnoreCase))
                {
                    db.RouteRecords.Add(new RouteRecord
                    {
                        RouteId = $"eh-route-{instance.ShortId}",
                        InstanceId = instance.Id,
                        HostHeader = instance.HostHeader,
                        UpstreamDial = instance.UpstreamTarget,
                        PreserveHost = instance.Driver == RuntimeDriverType.K3s
                    });
                }

                await db.SaveChangesAsync(ct);

                if (instance.Protocol.Equals("http", StringComparison.OrdinalIgnoreCase))
                {
                    var desiredRoutes = await db.RouteRecords
                        .Select(r => new RouteTarget(r.RouteId, r.HostHeader, r.UpstreamDial, r.PreserveHost))
                        .ToListAsync(ct);
                    await router.ReconcileRoutesAsync(desiredRoutes, ct);
                }

                eventBus.Publish(instance.Id, new InstanceEventMessage("ready", $"Lab online at {instance.AccessUrl}", "running", DateTimeOffset.UtcNow));
                return Results.Created($"/api/v1/instances/{instance.Id}", ToDto(instance));
            }
            catch (Exception ex)
            {
                instance.Status = InstanceStatus.Error;
                instance.ErrorDetail = ex.Message;
                instance.StoppedAtUtc = DateTimeOffset.UtcNow;
                if (lease is not null) await allocator.ReleaseAsync(instance.Id, CancellationToken.None);
                await db.SaveChangesAsync(CancellationToken.None);
                eventBus.Publish(instance.Id, new InstanceEventMessage("error", ex.Message, "error", DateTimeOffset.UtcNow));
                return Results.Problem(title: "Failed to launch lab instance", detail: ex.Message, statusCode: 500);
            }
        }).RequireRateLimiting("instances");

        group.MapPost("/instances/{id:guid}/extend", async (Guid id, HttpContext http, RangeDbContext db, CancellationToken ct) =>
        {
            var userId = http.User.GetUserId();
            var inst = await db.LabInstances.FirstOrDefaultAsync(i => i.Id == id, ct);
            if (inst is null) return Results.Problem(title: "Instance not found", statusCode: 404);
            if (inst.UserId != userId && !http.User.IsAdmin()) return Results.Forbid();
            if (inst.Status != InstanceStatus.Running)
            {
                return Results.Problem(title: "Instance not running", statusCode: 409);
            }

            var maxExpiry = inst.CreatedAtUtc.AddHours(3);
            var nextExpiry = inst.ExpiresAtUtc.AddMinutes(30);
            inst.ExpiresAtUtc = nextExpiry > maxExpiry ? maxExpiry : nextExpiry;
            await db.SaveChangesAsync(ct);

            return Results.Ok(ToDto(inst));
        });

        group.MapDelete("/instances/{id:guid}", async (
            Guid id,
            HttpContext http,
            RangeDbContext db,
            IEnumerable<IOrchestratorDriver> drivers,
            ISubnetPortAllocator allocator,
            IRouteManager router,
            IInstanceEventBus eventBus,
            CancellationToken ct) =>
        {
            var userId = http.User.GetUserId();
            var inst = await db.LabInstances.FirstOrDefaultAsync(i => i.Id == id, ct);
            if (inst is null) return Results.Problem(title: "Instance not found", detail: $"No lab instance '{id}' exists.", statusCode: 404);
            if (inst.UserId != userId && !http.User.IsAdmin()) return Results.Forbid();

            // Detach teardown from the browser request token so dialog dismissal/navigation cannot abort cleanup mid-way.
            using var stopCts = new CancellationTokenSource(TimeSpan.FromSeconds(30));
            var stopCt = stopCts.Token;

            var driver = drivers.FirstOrDefault(d => d.DriverType == inst.Driver);
            if (driver is not null && !string.IsNullOrEmpty(inst.RuntimeRef))
            {
                try
                {
                    await driver.StopAsync(inst, stopCt);
                }
                catch (Exception ex)
                {
                    return Results.Problem(
                        title: "Failed to stop lab runtime",
                        detail: $"Runtime cleanup failed for {inst.ShortId}: {ex.Message}",
                        statusCode: StatusCodes.Status502BadGateway);
                }
            }

            inst.Status = InstanceStatus.Expired;
            inst.StoppedAtUtc ??= DateTimeOffset.UtcNow;
            await allocator.ReleaseAsync(inst.Id, stopCt);

            var routes = await db.RouteRecords.Where(r => r.InstanceId == inst.Id).ToListAsync(stopCt);
            db.RouteRecords.RemoveRange(routes);
            await db.SaveChangesAsync(stopCt);

            var desired = await db.RouteRecords
                .Select(r => new RouteTarget(r.RouteId, r.HostHeader, r.UpstreamDial, r.PreserveHost))
                .ToListAsync(stopCt);
            await router.ReconcileRoutesAsync(desired, stopCt);

            eventBus.Publish(inst.Id, new InstanceEventMessage("stopped", "Lab instance stopped cleanly.", "expired", DateTimeOffset.UtcNow));
            return Results.NoContent();
        });

        group.MapGet("/instances/{id:guid}/events", async (
            Guid id,
            HttpContext http,
            RangeDbContext db,
            IEnumerable<IOrchestratorDriver> drivers,
            IInstanceEventBus eventBus,
            CancellationToken ct) =>
        {
            var userId = http.User.GetUserId();
            var inst = await db.LabInstances.FirstOrDefaultAsync(i => i.Id == id, ct);
            if (inst is null) return Results.Problem(title: "Instance not found", statusCode: 404);
            if (inst.UserId != userId && !http.User.IsAdmin()) return Results.Forbid();

            async IAsyncEnumerable<SseItem<InstanceEventMessage>> Stream([EnumeratorCancellation] CancellationToken streamCt)
            {
                yield return new SseItem<InstanceEventMessage>(
                    new InstanceEventMessage("snapshot", $"Status: {inst.Status}", inst.Status.ToString().ToLowerInvariant(), DateTimeOffset.UtcNow),
                    "lab");

                var driver = drivers.FirstOrDefault(d => d.DriverType == inst.Driver);
                if (driver is not null && inst.Status == InstanceStatus.Running)
                {
                    await foreach (var logLine in driver.StreamLogsAsync(inst, streamCt))
                    {
                        yield return new SseItem<InstanceEventMessage>(
                            new InstanceEventMessage("log", logLine, null, DateTimeOffset.UtcNow),
                            "log");
                    }
                }

                await foreach (var evt in eventBus.SubscribeAsync(inst.Id, streamCt))
                {
                    yield return new SseItem<InstanceEventMessage>(evt, "lab");
                }
            }

            return TypedResults.ServerSentEvents(Stream(ct));
        });

        return app;
    }

    internal static LabInstanceDto ToDto(LabInstance i) => new(
        i.Id, i.ShortId, i.ChallengeId,
        i.Driver.ToString().ToLowerInvariant(), i.Protocol,
        i.AccessUrl, i.HostHeader, i.Status.ToString().ToLowerInvariant(),
        i.ErrorDetail, i.CreatedAtUtc, i.ExpiresAtUtc);
}
