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
    public string? StopErrorMessage { get; set; }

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
        if (!string.IsNullOrEmpty(StopErrorMessage))
        {
            throw new InvalidOperationException(StopErrorMessage);
        }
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
        Assert.Equal(7, report.TopicsSynced);
        Assert.Equal(13, report.ChallengesSynced);
        Assert.True(report.DocsSynced >= 6);
    }

    [Fact]
    public async Task Search_Filtering_WriteupAvailability_And_UserInstances_Work_EndToEnd()
    {
        await using var factory = new RangeTestFactory();
        await factory.SeedChallengeAsync("lab-jwt", FlagMode.DynamicFile, null);
        await factory.SeedChallengeAsync("lab-nowu", FlagMode.StaticHash, "EH{static_nowu}");

        using (var scope = factory.Services.CreateScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<RangeDbContext>();
            var topic = await db.Topics.FirstAsync(t => t.Id == "01-web-http");
            topic.SkillTagsJson = """["http","jwt"]""";

            db.DocModules.Add(new DocModule
            {
                Id = "01-web-http/01-jwt-guide",
                TopicId = "01-web-http",
                Slug = "01-jwt-guide",
                Title = "JWT Security Guide",
                Order = 1,
                ReadTimeMinutes = 6,
                Difficulty = "medium",
                MarkdownBody = "# JWT Guide\nVerify header algorithms.",
                FilePath = "01-jwt-guide.md"
            });

            var jwtChal = await db.Challenges.FirstAsync(c => c.Id == "lab-jwt");
            jwtChal.Title = "JWT Header Forgery";
            jwtChal.TagsJson = """["jwt","bola"]""";
            jwtChal.Summary = "Exploit weak kid path handling.";

            var nowuChal = await db.Challenges.FirstAsync(c => c.Id == "lab-nowu");
            nowuChal.Title = "Cloud SSRF Pivot";
            nowuChal.TagsJson = """["ssrf","cloud"]""";
            nowuChal.Pillar = Pillar.Cloud;
            nowuChal.WriteupMarkdown = "# Writeup Unavailable\n\nNo walkthrough was provided.";

            await db.SaveChangesAsync();
        }

        using var client = factory.CreateClient();
        var reg1 = await client.PostAsJsonAsync("/api/v1/auth/register", new RegisterRequest("alice", "alice@club.org", "StrongPass123!", null));
        var auth1 = await reg1.Content.ReadFromJsonAsync<AuthResponse>();

        using var client2 = factory.CreateClient();
        var reg2 = await client2.PostAsJsonAsync("/api/v1/auth/register", new RegisterRequest("bob", "bob@club.org", "StrongPass123!", null));
        var auth2 = await reg2.Content.ReadFromJsonAsync<AuthResponse>();

        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", auth1!.Token);
        client2.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", auth2!.Token);

        // Launch lab-jwt for alice and verify GET /api/v1/instances scopes per user
        var launchResp = await client.PostAsync("/api/v1/challenges/lab-jwt/instances", null);
        Assert.Equal(HttpStatusCode.Created, launchResp.StatusCode);
        var inst = await launchResp.Content.ReadFromJsonAsync<LabInstanceDto>();

        var aliceInstances = await client.GetFromJsonAsync<UserInstancesResponse>("/api/v1/instances");
        Assert.NotNull(aliceInstances);
        Assert.Equal(1, aliceInstances!.ActiveCount);
        Assert.Equal(1, aliceInstances.MaxActiveInstancesPerUser);
        Assert.Single(aliceInstances.Instances);
        Assert.Equal("JWT Header Forgery", aliceInstances.Instances[0].ChallengeTitle);
        Assert.Equal("01-web-http", aliceInstances.Instances[0].TopicId);

        var bobInstances = await client2.GetFromJsonAsync<UserInstancesResponse>("/api/v1/instances");
        Assert.Equal(0, bobInstances!.ActiveCount);
        Assert.Empty(bobInstances.Instances);

        // Add study note and test writeup/tag/status filters
        var noteResp = await client.PostAsJsonAsync("/api/v1/challenges/lab-jwt/notes", new CreateStudyNoteRequest("Tip", "Check kid header."));
        Assert.Equal(HttpStatusCode.Created, noteResp.StatusCode);

        var runningOnly = await client.GetFromJsonAsync<List<ChallengeSummaryDto>>("/api/v1/challenges?status=running");
        Assert.Single(runningOnly!);
        Assert.Equal("lab-jwt", runningOnly![0].Id);
        Assert.NotNull(runningOnly[0].ActiveInstance);
        Assert.True(runningOnly[0].HasWriteup);
        Assert.Equal(1, runningOnly[0].StudyNotesCount);

        var unavailableWu = await client.GetFromJsonAsync<List<ChallengeSummaryDto>>("/api/v1/challenges?writeup=unavailable");
        Assert.Single(unavailableWu!);
        Assert.Equal("lab-nowu", unavailableWu![0].Id);
        Assert.False(unavailableWu[0].HasWriteup);

        var multiTag = await client.GetFromJsonAsync<List<ChallengeSummaryDto>>("/api/v1/challenges?tags=jwt,bola");
        Assert.Single(multiTag!);
        Assert.Equal("lab-jwt", multiTag![0].Id);

        // Search across topics, docs, challenges + tag facets
        var searchResp = await client.GetFromJsonAsync<CatalogSearchResponse>("/api/v1/search?q=JWT&tags=jwt");
        Assert.NotNull(searchResp);
        Assert.Single(searchResp!.Topics);
        Assert.Single(searchResp.Docs);
        Assert.Single(searchResp.Challenges);
        Assert.Contains(searchResp.AvailableTags, t => t.Tag == "jwt" && t.ChallengeCount == 1);

        // Complete module, solve lab-nowu independently, solve lab-jwt guided -> differentiate states
        var docDone = await client.PostAsync("/api/v1/topics/01-web-http/docs/01-jwt-guide/complete", null);
        Assert.Equal(HttpStatusCode.OK, docDone.StatusCode);

        await client.PostAsJsonAsync("/api/v1/challenges/lab-nowu/submit", new SubmitFlagRequest("EH{static_nowu}"));
        await client.PostAsync("/api/v1/challenges/lab-jwt/writeup/reveal", null);

        string jwtDynamicFlag;
        using (var scope = factory.Services.CreateScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<RangeDbContext>();
            jwtDynamicFlag = (await db.LabInstances.FirstAsync(i => i.Id == inst!.Id)).FlagSecretToken!;
        }
        await client.PostAsJsonAsync("/api/v1/challenges/lab-jwt/submit", new SubmitFlagRequest(jwtDynamicFlag));

        // Stop running instance -> active instances clears to 0
        await client.DeleteAsync($"/api/v1/instances/{inst!.Id}");
        var afterStop = await client.GetFromJsonAsync<UserInstancesResponse>("/api/v1/instances");
        Assert.Equal(0, afterStop!.ActiveCount);

        var indep = await client.GetFromJsonAsync<List<ChallengeSummaryDto>>("/api/v1/challenges?status=independent");
        Assert.Single(indep!);
        Assert.Equal("lab-nowu", indep![0].Id);

        var guided = await client.GetFromJsonAsync<List<ChallengeSummaryDto>>("/api/v1/challenges?status=guided");
        Assert.Single(guided!);
        Assert.Equal("lab-jwt", guided![0].Id);

        var topicsFiltered = await client.GetFromJsonAsync<List<TopicSummaryDto>>("/api/v1/topics?completion=completed");
        Assert.Single(topicsFiltered!);
        Assert.Equal(1, topicsFiltered![0].DocsCompleted);
        Assert.Equal(1, topicsFiltered[0].IndependentChallengesSolved);
        Assert.Equal(1, topicsFiltered[0].GuidedChallengesSolved);
        Assert.Equal(1, topicsFiltered[0].ChallengesWithWriteupCount);
    }

    [Fact]
    public async Task MindsetGuide_Workflow_UnlocksStepsProgressively_And_RecordsSolveMode()
    {
        await using var factory = new RangeTestFactory();
        await factory.SeedChallengeAsync("lab-mindset", FlagMode.StaticHash, "EH{mindset_flag_ok}");
        await factory.SeedChallengeAsync("lab-blind", FlagMode.StaticHash, "EH{blind_flag_ok}");

        using (var scope = factory.Services.CreateScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<RangeDbContext>();
            var ch = await db.Challenges.FirstAsync(c => c.Id == "lab-mindset");
            ch.GuidedStepsJson = """
                [
                  {"Id":"s1","Phase":"recon","Title":"Map headers","Prompt":"Inspect headers on /","SearchKeywords":["RFC 9110"],"CheckpointQuestion":"What proxy header exists?"},
                  {"Id":"s2","Phase":"search","Title":"Check routing docs","Prompt":"Search URL override behavior","SearchKeywords":["X-Original-URL"],"CheckpointQuestion":"How are rewrites handled?"}
                ]
                """;
            await db.SaveChangesAsync();
        }

        using var guidedClient = factory.CreateClient();
        var reg1 = await guidedClient.PostAsJsonAsync("/api/v1/auth/register", new RegisterRequest("mentor", "mentor@club.org", "StrongPass123!", null));
        var auth1 = await reg1.Content.ReadFromJsonAsync<AuthResponse>();
        guidedClient.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", auth1!.Token);

        // Before enabling, prompts and search keywords must be redacted
        var detailBefore = await guidedClient.GetFromJsonAsync<ChallengeDetailDto>("/api/v1/challenges/lab-mindset");
        Assert.NotNull(detailBefore?.MindsetGuide);
        Assert.False(detailBefore!.MindsetGuide!.MindsetModeActive);
        Assert.Equal(0, detailBefore.MindsetGuide.UnlockedCount);
        Assert.Equal(2, detailBefore.MindsetGuide.TotalCount);
        Assert.Null(detailBefore.MindsetGuide.Steps[0].Prompt);
        Assert.Empty(detailBefore.MindsetGuide.Steps[0].SearchKeywords);

        // Enabling unlocks step 1 only
        var enableResp = await guidedClient.PostAsync("/api/v1/challenges/lab-mindset/guide/enable", null);
        Assert.Equal(HttpStatusCode.OK, enableResp.StatusCode);
        var enabled = await enableResp.Content.ReadFromJsonAsync<ChallengeGuideStateDto>();
        Assert.True(enabled!.MindsetModeActive);
        Assert.Equal(1, enabled.UnlockedCount);
        Assert.True(enabled.Steps[0].Unlocked);
        Assert.Equal("Inspect headers on /", enabled.Steps[0].Prompt);
        Assert.False(enabled.Steps[1].Unlocked);
        Assert.Null(enabled.Steps[1].Prompt);

        // Next unlocks step 2
        var nextResp = await guidedClient.PostAsync("/api/v1/challenges/lab-mindset/guide/next", null);
        Assert.Equal(HttpStatusCode.OK, nextResp.StatusCode);
        var stepped = await nextResp.Content.ReadFromJsonAsync<ChallengeGuideStateDto>();
        Assert.Equal(2, stepped!.UnlockedCount);
        Assert.True(stepped.Steps[1].Unlocked);
        Assert.Equal("Search URL override behavior", stepped.Steps[1].Prompt);

        // Solving after enabling Mindset Guide records SolveMode="mindset" and IsGuided=true
        var submitMindset = await guidedClient.PostAsJsonAsync("/api/v1/challenges/lab-mindset/submit", new SubmitFlagRequest("EH{mindset_flag_ok}"));
        var resMindset = await submitMindset.Content.ReadFromJsonAsync<SubmitFlagResponse>();
        Assert.True(resMindset!.Correct);
        Assert.True(resMindset.IsGuided);
        Assert.Equal("mindset", resMindset.SolveMode);

        // Blind solve without guide or writeup remains SolveMode="independent" and IsGuided=false
        var submitBlind = await guidedClient.PostAsJsonAsync("/api/v1/challenges/lab-blind/submit", new SubmitFlagRequest("EH{blind_flag_ok}"));
        var resBlind = await submitBlind.Content.ReadFromJsonAsync<SubmitFlagResponse>();
        Assert.True(resBlind!.Correct);
        Assert.False(resBlind.IsGuided);
        Assert.Equal("independent", resBlind.SolveMode);
    }

    [Fact]
    public async Task StopInstance_Is_Idempotent_And_Surfaces_Runtime_Errors_As_502()
    {
        await using var factory = new RangeTestFactory();
        await factory.SeedChallengeAsync("header-proxy-bypass", FlagMode.DynamicFile, null);
        using var client = factory.CreateClient();

        var reg = await client.PostAsJsonAsync("/api/v1/auth/register", new RegisterRequest("stopper", "stop@club.org", "StrongPass123!", null));
        var auth = await reg.Content.ReadFromJsonAsync<AuthResponse>();
        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", auth!.Token);

        var launch = await client.PostAsync("/api/v1/challenges/header-proxy-bypass/instances", null);
        Assert.Equal(HttpStatusCode.Created, launch.StatusCode);
        var inst = await launch.Content.ReadFromJsonAsync<LabInstanceDto>();
        Assert.NotNull(inst);

        // Runtime failure returns 502 ProblemDetails with actionable detail instead of silent 500
        factory.FakeDocker.StopErrorMessage = "Simulated docker proxy 403";
        var failedStop = await client.DeleteAsync($"/api/v1/instances/{inst!.Id}");
        Assert.Equal(HttpStatusCode.BadGateway, failedStop.StatusCode);
        var problemBody = await failedStop.Content.ReadAsStringAsync();
        Assert.Contains("Simulated docker proxy 403", problemBody);

        // Clearing runtime failure allows stopping cleanly + second DELETE remains idempotent
        factory.FakeDocker.StopErrorMessage = null;
        var firstStop = await client.DeleteAsync($"/api/v1/instances/{inst.Id}");
        Assert.Equal(HttpStatusCode.NoContent, firstStop.StatusCode);

        var secondStop = await client.DeleteAsync($"/api/v1/instances/{inst.Id}");
        Assert.Equal(HttpStatusCode.NoContent, secondStop.StatusCode);

        var afterStop = await client.GetFromJsonAsync<UserInstancesResponse>("/api/v1/instances");
        Assert.Equal(0, afterStop!.ActiveCount);
        Assert.Empty(afterStop.Instances);
    }
}
