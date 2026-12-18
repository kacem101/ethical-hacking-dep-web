using System.Text;
using System.Threading.RateLimiting;
using EthicalHacking.Api.Auth;
using EthicalHacking.Api.Endpoints;
using EthicalHacking.Core.Interfaces;
using EthicalHacking.Core.Options;
using EthicalHacking.Infrastructure.Content;
using EthicalHacking.Infrastructure.Orchestration;
using EthicalHacking.Infrastructure.Persistence;
using EthicalHacking.Infrastructure.Routing;
using EthicalHacking.Infrastructure.Security;
using EthicalHacking.Infrastructure.Workers;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.RateLimiting;
using Microsoft.EntityFrameworkCore;
using Microsoft.IdentityModel.Tokens;
using Scalar.AspNetCore;

var builder = WebApplication.CreateBuilder(args);

builder.Services.Configure<RangeOptions>(builder.Configuration.GetSection(RangeOptions.SectionName));
builder.Services.Configure<DatabaseOptions>(builder.Configuration.GetSection(DatabaseOptions.SectionName));
builder.Services.Configure<JwtOptions>(builder.Configuration.GetSection(JwtOptions.SectionName));
builder.Services.Configure<DockerOptions>(builder.Configuration.GetSection(DockerOptions.SectionName));
builder.Services.Configure<CaddyOptions>(builder.Configuration.GetSection(CaddyOptions.SectionName));
builder.Services.Configure<K8sOptions>(builder.Configuration.GetSection(K8sOptions.SectionName));
builder.Services.Configure<TunnelOptions>(builder.Configuration.GetSection(TunnelOptions.SectionName));

var connStr = builder.Configuration.GetSection(DatabaseOptions.SectionName).Get<DatabaseOptions>()?.ConnectionString;
if (!string.IsNullOrWhiteSpace(connStr))
{
    builder.Services.AddDbContext<RangeDbContext>(opt => opt.UseNpgsql(connStr));
}

var jwtOpts = builder.Configuration.GetSection(JwtOptions.SectionName).Get<JwtOptions>() ?? new JwtOptions();
var signingBytes = Encoding.UTF8.GetBytes(jwtOpts.SigningKey.PadRight(32, '0'));

builder.Services
    .AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.MapInboundClaims = false;
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = jwtOpts.Issuer,
            ValidAudience = jwtOpts.Audience,
            IssuerSigningKey = new SymmetricSecurityKey(signingBytes),
            NameClaimType = "name",
            RoleClaimType = "role"
        };
        options.Events = new JwtBearerEvents
        {
            OnMessageReceived = ctx =>
            {
                if (string.IsNullOrEmpty(ctx.Token) &&
                    !ctx.Request.Headers.ContainsKey("Authorization") &&
                    ctx.Request.Cookies.TryGetValue(JwtTokenService.CookieName, out var cookieToken))
                {
                    ctx.Token = cookieToken;
                }
                return Task.CompletedTask;
            }
        };
    });

builder.Services.AddAuthorization();
builder.Services.AddProblemDetails();
builder.Services.AddOpenApi();

builder.Services.AddCors(opt =>
{
    opt.AddDefaultPolicy(policy =>
        policy.WithOrigins("http://localhost:3000", "http://127.0.0.1:3000", "http://labs.localhost:8080")
            .AllowAnyHeader()
            .AllowAnyMethod()
            .AllowCredentials());
});

builder.Services.AddRateLimiter(options =>
{
    options.RejectionStatusCode = StatusCodes.Status429TooManyRequests;
    options.AddFixedWindowLimiter("auth", o => { o.PermitLimit = 20; o.Window = TimeSpan.FromMinutes(1); });
    options.AddFixedWindowLimiter("flags", o => { o.PermitLimit = 15; o.Window = TimeSpan.FromMinutes(1); });
    options.AddFixedWindowLimiter("instances", o => { o.PermitLimit = 10; o.Window = TimeSpan.FromMinutes(1); });
});

builder.Services.AddScoped<IPasswordHasher, Argon2PasswordHasher>();
builder.Services.AddScoped<JwtTokenService>();
builder.Services.AddSingleton<IFlagService, FlagService>();
builder.Services.AddScoped<ISubnetPortAllocator, SubnetPortAllocator>();
builder.Services.AddScoped<IContentSyncService, ContentSyncService>();
builder.Services.AddSingleton<IInstanceEventBus, InMemoryInstanceEventBus>();
builder.Services.AddSingleton<IRouteManager, CaddyRouteManager>();
builder.Services.AddSingleton<ITunnelManager, CloudflaredTunnelManager>();
builder.Services.AddSingleton<IOrchestratorDriver, DockerOrchestratorDriver>();
builder.Services.AddSingleton<IOrchestratorDriver, K3sOrchestratorDriver>();

builder.Services.AddSingleton<InstanceReaperWorker>();
builder.Services.AddHostedService<StartupReconciliationService>();
builder.Services.AddHostedService(sp => sp.GetRequiredService<InstanceReaperWorker>());

var app = builder.Build();

app.UseExceptionHandler();
app.UseCors();
app.UseRateLimiter();
app.UseAuthentication();
app.UseAuthorization();

app.MapOpenApi();
app.MapScalarApiReference();

app.MapGet("/healthz", () => Results.Ok(new { status = "ok", service = "ethical-hacking-api" }));

app.MapAuthEndpoints();
app.MapTopicEndpoints();
app.MapChallengeEndpoints();
app.MapSearchEndpoints();
app.MapWriteupEndpoints();
app.MapInstanceEndpoints();
app.MapProgressEndpoints();
app.MapAdminEndpoints();

app.Run();

public partial class Program;
