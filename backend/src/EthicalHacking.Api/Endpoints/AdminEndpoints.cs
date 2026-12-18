using EthicalHacking.Api.Auth;
using EthicalHacking.Api.Contracts;
using EthicalHacking.Core.Entities;
using EthicalHacking.Core.Interfaces;
using EthicalHacking.Core.Options;
using EthicalHacking.Infrastructure.Persistence;
using EthicalHacking.Infrastructure.Workers;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

namespace EthicalHacking.Api.Endpoints;

public static class AdminEndpoints
{
    public static IEndpointRouteBuilder MapAdminEndpoints(this IEndpointRouteBuilder app)
    {
        var group = app.MapGroup("/api/v1/admin").WithTags("Admin").RequireAuthorization(p => p.RequireRole(nameof(UserRole.Admin)));

        group.MapGet("/health", async (
            RangeDbContext db,
            IRouteManager router,
            ITunnelManager tunnel,
            IOptions<K8sOptions> k8sOpts,
            IOptions<RangeOptions> rangeOpts,
            CancellationToken ct) =>
        {
            var dbOk = await db.Database.CanConnectAsync(ct);
            var caddyOk = await router.IsHealthyAsync(ct);
            var t = await tunnel.GetStatusAsync(ct);
            var active = await db.LabInstances.CountAsync(
                i => i.Status == InstanceStatus.Running || i.Status == InstanceStatus.Starting, ct);

            return Results.Ok(new AdminHealthDto(
                dbOk,
                caddyOk,
                k8sOpts.Value.Enabled,
                rangeOpts.Value.ExposureMode.ToString(),
                active,
                rangeOpts.Value.MaxTotalActiveLabs,
                new TunnelDto(t.Key, t.Mode, t.IsRunning, t.PublicUrl, t.TargetUrl, t.ProcessId)));
        });

        group.MapPost("/sync", async (IContentSyncService sync, CancellationToken ct) =>
        {
            var report = await sync.SyncFromDiskAsync(ct);
            return Results.Ok(report);
        });

        group.MapGet("/instances", async (int? limit, RangeDbContext db, CancellationToken ct) =>
        {
            var bounded = Math.Clamp(limit ?? 50, 1, 100);
            var users = await db.Users.ToDictionaryAsync(u => u.Id, u => u.Username, ct);
            var list = await db.LabInstances
                .Where(i => i.Status == InstanceStatus.Running || i.Status == InstanceStatus.Starting)
                .OrderByDescending(i => i.CreatedAtUtc)
                .Take(bounded)
                .ToListAsync(ct);

            return Results.Ok(list.Select(i => new AdminInstanceDto(
                i.Id,
                i.ShortId,
                users.GetValueOrDefault(i.UserId, i.UserId.ToString()),
                i.ChallengeId,
                i.Driver.ToString().ToLowerInvariant(),
                i.AccessUrl,
                i.HostHeader,
                i.Status.ToString().ToLowerInvariant(),
                i.ExpiresAtUtc)));
        });

        group.MapPost("/reap", async (InstanceReaperWorker reaper, CancellationToken ct) =>
        {
            await reaper.RunTickAsync(ct);
            return Results.Ok(new { reconciled = true, timestampUtc = DateTimeOffset.UtcNow });
        });

        group.MapPost("/tunnels/quick/start", async (
            StartQuickTunnelRequest? req,
            ITunnelManager tunnel,
            IOptions<RangeOptions> rangeOpts,
            CancellationToken ct) =>
        {
            var target = string.IsNullOrWhiteSpace(req?.TargetUrl)
                ? $"http://eh-caddy:{rangeOpts.Value.ProxyPort}"
                : req.TargetUrl;
            var status = await tunnel.StartQuickFallbackAsync(target, ct);
            return Results.Ok(new TunnelDto(status.Key, status.Mode, status.IsRunning, status.PublicUrl, status.TargetUrl, status.ProcessId));
        });

        group.MapPost("/tunnels/quick/stop", async (ITunnelManager tunnel, CancellationToken ct) =>
        {
            await tunnel.StopQuickFallbackAsync(ct);
            return Results.NoContent();
        });

        return app;
    }
}
