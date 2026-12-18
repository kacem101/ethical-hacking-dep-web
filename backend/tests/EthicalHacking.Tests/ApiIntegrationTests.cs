using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Runtime.CompilerServices;
using EthicalHacking.Api.Contracts;
using EthicalHacking.Core.Entities;
using EthicalHacking.Core.Interfaces;
using EthicalHacking.Core.Manifests;
using EthicalHacking.Infrastructure.Persistence;
using EthicalHacking.Infrastructure.Workers;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Xunit;

namespace EthicalHacking.Tests;

public sealed class FakeDockerDriver : IOrchestratorDriver
{
    public RuntimeDriverType DriverType => RuntimeDriverType.Docker;
    public List<string> StoppedShortIds { get; } = [];

    public Task<LaunchResult> StartAsync(
        LabInstance instance,
        Challenge challenge,
        ChallengeManifest manifest,
        PortLease lease,
        string? dynamicFlag,
        CancellationToken ct) =>
        Task.FromResult(new LaunchResult(
            $"docker:{instance.ShortId}",
            $"eh-inst-{instance.ShortId}-web:{manifest.Runtime.EntryPort}",
            $"{instance.ShortId}.labs.localhost",
            $"http://{instance.ShortId}.labs.localhost:8080"));

    public Task StopAsync(LabInstance instance, CancellationToken ct)
    {
        StoppedShortIds.Add(instance.ShortId);
        return Task.CompletedTask;
    }

    public Task<string> GetRuntimeStatusAsync(LabInstance instance, CancellationToken ct) => Task.FromResult("running");
    public async IAsyncEnumerable<string> StreamLogsAsync(LabInstance instance, [EnumeratorCancellation] CancellationToken ct) { await Task.CompletedTask; yield break; }
    public Task<IReadOnlyList<string>> ListManagedRefsAsync(CancellationToken ct) => Task.FromResult<IReadOnlyList<string>>([]);
    public Task CleanupOrphanRefAsync(string runtimeRef, CancellationToken ct) => Task.CompletedTask;
}

public sealed class FakeRouteManager : IRouteManager
{
    public List<RouteTarget> LastReconciled { get; private set; } = [];
    public Task<bool> IsHealthyAsync(CancellationToken ct) => Task.FromResult(true);

    public Task ReconcileRoutesAsync(IReadOnlyCollection<RouteTarget> desiredRoutes, CancellationToken ct)
    {
        LastReconciled = desiredRoutes.ToList();
        return Task.CompletedTask;
    }
}

public sealed class RangeTestFactory : WebApplicationFactory<Program>
{
    private readonly string _dbName = "eh_test_" + Guid.NewGuid().ToString("N");
    public FakeDockerDriver FakeDocker { get; } = new();
    public FakeRouteManager FakeRouter { get; } = new();

    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.UseSetting("Range:ContentRoot", Path.GetTempPath());
        builder.UseSetting("Range:MaxActiveInstancesPerUser", "1");
        builder.UseSetting("Range:AllowLocalBuild", "true");
        builder.UseSetting("K8s:Enabled", "false");

        builder.ConfigureServices(services =>
        {
            services.RemoveAll<DbContextOptions<RangeDbContext>>();
            services.RemoveAll<RangeDbContext>();
            services.AddDbContext<RangeDbContext>(opt =>
                opt.UseInMemoryDatabase(_dbName)
                   .ConfigureWarnings(w => w.Ignore(InMemoryEventId.TransactionIgnoredWarning)));

            services.RemoveAll<IOrchestratorDriver>();
            services.AddSingleton<IOrchestratorDriver>(FakeDocker);

            services.RemoveAll<IRouteManager>();
            services.AddSingleton<IRouteManager>(FakeRouter);
        });
    }

    public async Task SeedChallengeAsync(string challengeId = "lab-http-headers", FlagMode flagMode = FlagMode.StaticHash, string? staticFlag = "EH{test_static_123}")
    {
        using var scope = Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<RangeDbContext>();
        var flagSvc = scope.ServiceProvider.GetRequiredService<IFlagService>();

        if (!await db.Topics.AnyAsync(t => t.Id == "01-web-http"))
        {
            db.Topics.Add(new Topic
            {
                Id = "01-web-http",
                Title = "HTTP Foundations",
                Order = 1,
                Pillar = Pillar.Web,
                Summary = "HTTP fundamentals",
                SkillTagsJson = """["http"]"""
            });
        }

        if (!await db.Challenges.AnyAsync(c => c.Id == challengeId))
        {
            var yaml = $$"""
                id: {{challengeId}}
                topic_id: 01-web-http
                title: Test HTTP Lab
                pillar: web
                difficulty: easy
                points: 150
                tags: [http, headers]
                authors: [{ name: Alice }]
                summary: Test challenge
                runtime:
                  driver: docker
                  ttl_minutes: 60
                  entry_service: web
                  entry_port: 8080
                  protocol: http
                  services:
                    - name: web
                      image: eh/test:local
                      network_tier: edge
                      read_only_rootfs: true
                      user: "1000:1000"
                      resources:
                        cpu: 0.5
                        memory_mb: 128
                        pids_limit: 64
                flag:
                  mode: {{(flagMode == FlagMode.StaticHash ? "static_hash" : "dynamic_file")}}
                  flag_target_service: web
                  pattern: "EH{...}"
                solution:
                  writeup_path: solution/WRITEUP.md
                  verify_script: solution/verify.py
                """;

            db.Challenges.Add(new Challenge
            {
                Id = challengeId,
                TopicId = "01-web-http",
                Title = "Test HTTP Lab",
                Pillar = Pillar.Web,
                Difficulty = Difficulty.Easy,
                Points = 150,
                TagsJson = """["http","headers"]""",
                AuthorsJson = """[{"name":"Alice"}]""",
                Summary = "Test challenge",
                Driver = RuntimeDriverType.Docker,
                FlagMode = flagMode,
                StaticFlagSha256 = staticFlag is null ? null : flagSvc.HashFlag(staticFlag),
                ManifestYaml = yaml,
                ContentDir = Path.GetTempPath(),
                WriteupMarkdown = "# Walkthrough\nUse `X-Forwarded-For`.",
                VerifyScriptPath = "verify.py"
            });
        }

        await db.SaveChangesAsync();
    }
}

public sealed class ApiIntegrationTests
{
    [Fact]
    public async Task Register_FirstUser_IsAdmin_Second_IsMember_And_Enforces_Admin_RBAC()
    {
        await using var factory = new RangeTestFactory();
        using var client = factory.CreateClient();

        var reg1 = await client.PostAsJsonAsync("/api/v1/auth/register", new RegisterRequest("chef", "chef@club.org", "StrongPass123!", "chef-gh"));
        Assert.Equal(HttpStatusCode.Created, reg1.StatusCode);
        var auth1 = await reg1.Content.ReadFromJsonAsync<AuthResponse>();
        Assert.Equal("admin", auth1!.User.Role);

        var reg2 = await client.PostAsJsonAsync("/api/v1/auth/register", new RegisterRequest("member1", "m1@club.org", "StrongPass123!", null));
        Assert.Equal(HttpStatusCode.Created, reg2.StatusCode);
        var auth2 = await reg2.Content.ReadFromJsonAsync<AuthResponse>();
        Assert.Equal("member", auth2!.User.Role);

        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", auth2.Token);
        var adminProbe = await client.GetAsync("/api/v1/admin/health");
        Assert.Equal(HttpStatusCode.Forbidden, adminProbe.StatusCode);

        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", auth1.Token);
        var adminOk = await client.GetAsync("/api/v1/admin/health");
        Assert.Equal(HttpStatusCode.OK, adminOk.StatusCode);
    }

    [Fact]
    public async Task Launch_Quota_WriteupReveal_GuidedSolve_And_Cleanup_Work_EndToEnd()
    {
        await using var factory = new RangeTestFactory();
        await factory.SeedChallengeAsync("lab-1", FlagMode.DynamicFile, null);
        await factory.SeedChallengeAsync("lab-2", FlagMode.StaticHash, "EH{static_ok}");

        using var client = factory.CreateClient();
        var reg = await client.PostAsJsonAsync("/api/v1/auth/register", new RegisterRequest("learner", "l@club.org", "StrongPass123!", null));
        var auth = await reg.Content.ReadFromJsonAsync<AuthResponse>();
        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", auth!.Token);

        // 1. Launch Lab 1 -> registers route in Caddy and returns URL.
        var launch1 = await client.PostAsync("/api/v1/challenges/lab-1/instances", null);
        Assert.Equal(HttpStatusCode.Created, launch1.StatusCode);
        var inst = await launch1.Content.ReadFromJsonAsync<LabInstanceDto>();
        Assert.Single(factory.FakeRouter.LastReconciled);

        // 2. Per-user active quota = 1 -> launching Lab 2 returns 409 Conflict ProblemDetails.
        var launch2 = await client.PostAsync("/api/v1/challenges/lab-2/instances", null);
        Assert.Equal(HttpStatusCode.Conflict, launch2.StatusCode);

        // 3. Reveal writeup before solve -> tracked as Guided solve on flag submission.
        var revealResp = await client.PostAsync("/api/v1/challenges/lab-1/writeup/reveal", null);
        Assert.Equal(HttpStatusCode.OK, revealResp.StatusCode);
        var writeup = await revealResp.Content.ReadFromJsonAsync<WriteupResponse>();
        Assert.True(writeup!.RevealedBeforeSolve);

        // Read dynamic flag from DB as test oracle & submit.
        string dynamicFlag;
        using (var scope = factory.Services.CreateScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<RangeDbContext>();
            dynamicFlag = (await db.LabInstances.FirstAsync(i => i.Id == inst!.Id)).FlagSecretToken!;
        }

        var submitResp = await client.PostAsJsonAsync("/api/v1/challenges/lab-1/submit", new SubmitFlagRequest(dynamicFlag));
        var submit = await submitResp.Content.ReadFromJsonAsync<SubmitFlagResponse>();
        Assert.True(submit!.Correct);
        Assert.True(submit.IsGuided);
        Assert.Equal(150, submit.PointsAwarded);

        // 4. Stop instance -> removes Caddy route & releases lease.
        var delResp = await client.DeleteAsync($"/api/v1/instances/{inst!.Id}");
        Assert.Equal(HttpStatusCode.NoContent, delResp.StatusCode);
        Assert.Empty(factory.FakeRouter.LastReconciled);
        Assert.Contains(inst.ShortId, factory.FakeDocker.StoppedShortIds);

        // 5. Progress reflects Guided solve accurately.
        var progress = await client.GetFromJsonAsync<UserProgressDto>("/api/v1/progress/me");
        Assert.Equal(150, progress!.TotalPoints);
        Assert.Equal(0, progress.IndependentSolves);
        Assert.Equal(1, progress.GuidedSolves);
    }

    [Fact]
    public async Task Reaper_Expires_PastDue_Instance_And_Reconciles_Caddy_Routes()
    {
        await using var factory = new RangeTestFactory();
        await factory.SeedChallengeAsync("lab-reap", FlagMode.StaticHash, "EH{ok}");
        using var client = factory.CreateClient();
        var reg = await client.PostAsJsonAsync("/api/v1/auth/register", new RegisterRequest("reapuser", "r@club.org", "StrongPass123!", null));
        var auth = await reg.Content.ReadFromJsonAsync<AuthResponse>();
        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", auth!.Token);

        var launch = await client.PostAsync("/api/v1/challenges/lab-reap/instances", null);
        var inst = await launch.Content.ReadFromJsonAsync<LabInstanceDto>();
        Assert.NotNull(inst);

        using (var scope = factory.Services.CreateScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<RangeDbContext>();
            var row = await db.LabInstances.FirstAsync(i => i.Id == inst.Id);
            row.ExpiresAtUtc = DateTimeOffset.UtcNow.AddMinutes(-5);
            await db.SaveChangesAsync();

            var reaper = scope.ServiceProvider.GetRequiredService<InstanceReaperWorker>();
            await reaper.RunTickAsync(CancellationToken.None);
        }

        using (var verifyScope = factory.Services.CreateScope())
        {
            var db = verifyScope.ServiceProvider.GetRequiredService<RangeDbContext>();
            var updated = await db.LabInstances.AsNoTracking().FirstAsync(i => i.Id == inst.Id);
            Assert.Equal(InstanceStatus.Expired, updated.Status);
            Assert.Empty(await db.PortLeases.ToListAsync());
            Assert.Empty(await db.RouteRecords.ToListAsync());
            Assert.Empty(factory.FakeRouter.LastReconciled);
        }
    }

    [Fact]
    public async Task ContentSyncService_Syncs_All_Starter_Topics_Docs_And_Challenges()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null && !Directory.Exists(Path.Combine(dir.FullName, "content")))
        {
            dir = dir.Parent;
        }
        var contentDir = dir is not null ? Path.Combine(dir.FullName, "content") : string.Empty;
        Assert.True(Directory.Exists(contentDir), "Expected content directory in repository ancestors");

        await using var factory = new RangeTestFactory();
        using var scope = factory.Services.CreateScope();
        var sync = new EthicalHacking.Infrastructure.Content.ContentSyncService(
            scope.ServiceProvider.GetRequiredService<RangeDbContext>(),
            Microsoft.Extensions.Options.Options.Create(new EthicalHacking.Core.Options.RangeOptions
            {
                ContentRoot = contentDir,
                AllowLocalBuild = true
            }),
            scope.ServiceProvider.GetRequiredService<Microsoft.Extensions.Logging.ILogger<EthicalHacking.Infrastructure.Content.ContentSyncService>>());

        var report = await sync.SyncFromDiskAsync(CancellationToken.None);
        Assert.Empty(report.Warnings);
        Assert.Equal(6, report.TopicsSynced);
        Assert.Equal(5, report.ChallengesSynced);
        Assert.True(report.DocsSynced >= 6);
    }
}
