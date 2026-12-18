using System.Net.Http.Json;
using System.Net.Sockets;
using System.Text.Json;
using System.Text.Json.Nodes;
using EthicalHacking.Core.Interfaces;
using EthicalHacking.Core.Options;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace EthicalHacking.Infrastructure.Routing;

public sealed class CaddyRouteManager : IRouteManager, IDisposable
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);
    private readonly CaddyOptions _options;
    private readonly ILogger<CaddyRouteManager> _logger;
    private readonly HttpClient _client;
    private readonly SemaphoreSlim _syncLock = new(1, 1);

    public CaddyRouteManager(IOptions<CaddyOptions> options, ILogger<CaddyRouteManager> logger)
    {
        _options = options.Value;
        _logger = logger;
        _client = BuildClient(_options.AdminEndpoint);
    }

    public async Task<bool> IsHealthyAsync(CancellationToken ct)
    {
        try
        {
            using var resp = await _client.GetAsync("/config/apps/http/servers", ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogDebug(ex, "Caddy admin health probe failed.");
            return false;
        }
    }

    public async Task ReconcileRoutesAsync(IReadOnlyCollection<RouteTarget> desiredRoutes, CancellationToken ct)
    {
        await _syncLock.WaitAsync(ct);
        try
        {
            var routePath = $"/config/apps/http/servers/{_options.ServerName}/routes";
            using var currentResp = await _client.GetAsync(routePath, ct);
            if (!currentResp.IsSuccessStatusCode)
            {
                _logger.LogWarning("Unable to query Caddy routes ({Status}); skipping reconcile tick.", currentResp.StatusCode);
                return;
            }

            var currentJson = await currentResp.Content.ReadAsStringAsync(ct);
            var existingArray = JsonNode.Parse(currentJson)?.AsArray() ?? new JsonArray();

            // Preserve static non-dynamic routes (e.g. eh-healthz, eh-fallback-web) and replace dynamic eh-inst-* routes cleanly.
            var staticRoutes = existingArray
                .Where(n => n?["@id"]?.GetValue<string>() is not string id || !id.StartsWith("eh-route-", StringComparison.Ordinal))
                .Select(n => n!.DeepClone())
                .ToList();

            var existingDynamic = existingArray
                .Where(n => n?["@id"]?.GetValue<string>() is string id && id.StartsWith("eh-route-", StringComparison.Ordinal))
                .Select(n => n!["@id"]!.GetValue<string>())
                .OrderBy(x => x, StringComparer.Ordinal)
                .ToList();

            var desiredIds = desiredRoutes.Select(r => r.RouteId).OrderBy(x => x, StringComparer.Ordinal).ToList();
            if (existingDynamic.SequenceEqual(desiredIds, StringComparer.Ordinal))
            {
                // Verify upstreams and proxy trust policy didn't drift for identical IDs.
                var upstreamsMatch = desiredRoutes.All(d =>
                {
                    var match = existingArray.FirstOrDefault(n => n?["@id"]?.GetValue<string>() == d.RouteId);
                    var handleArray = match?["handle"]?.AsArray();
                    var proxyNode = handleArray?.FirstOrDefault(h => h?["handler"]?.GetValue<string>() == "reverse_proxy");
                    var dial = proxyNode?["upstreams"]?[0]?["dial"]?.GetValue<string>();
                    var hasTrustedProxies = proxyNode?["trusted_proxies"] is JsonArray { Count: > 0 };
                    var hasConnForward = handleArray?.Any(h =>
                        h?["handler"]?.GetValue<string>() == "headers" &&
                        h?["request"]?["set"]?["X-Forwarded-Connection"] is not null) == true;
                    return hasTrustedProxies && hasConnForward && string.Equals(dial, d.UpstreamDial, StringComparison.Ordinal);
                });
                if (upstreamsMatch)
                {
                    return;
                }
            }

            var nextRoutes = new JsonArray();

            // Insert dynamic lab routes BEFORE catch-all fallback web route so *.labs.* matches first.
            var healthRoutes = staticRoutes.Where(n => n["@id"]?.GetValue<string>() == "eh-healthz").ToList();
            var otherStatic = staticRoutes.Where(n => n["@id"]?.GetValue<string>() != "eh-healthz").ToList();

            foreach (var hr in healthRoutes) nextRoutes.Add(hr);
            foreach (var route in desiredRoutes)
            {
                nextRoutes.Add(BuildCaddyRouteNode(route));
            }
            foreach (var st in otherStatic) nextRoutes.Add(st);

            using var patchResp = await _client.PatchAsJsonAsync(routePath, nextRoutes, JsonOpts, ct);
            if (!patchResp.IsSuccessStatusCode)
            {
                var body = await patchResp.Content.ReadAsStringAsync(ct);
                _logger.LogWarning("Caddy route reconcile PATCH returned {Status}: {Body}", patchResp.StatusCode, body);
            }
            else
            {
                _logger.LogInformation("Reconciled {Count} dynamic lab routes with Caddy.", desiredRoutes.Count);
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Caddy route reconciliation failed; will retry on next tick.");
        }
        finally
        {
            _syncLock.Release();
        }
    }

    public static JsonObject BuildCaddyRouteNode(RouteTarget route)
    {
        var reverseProxy = new JsonObject
        {
            ["handler"] = "reverse_proxy",
            ["trusted_proxies"] = new JsonArray("0.0.0.0/0", "::/0"),
            ["upstreams"] = new JsonArray(new JsonObject { ["dial"] = route.UpstreamDial })
        };

        var handlers = new JsonArray
        {
            new JsonObject
            {
                ["handler"] = "headers",
                ["request"] = new JsonObject
                {
                    ["set"] = new JsonObject
                    {
                        ["X-Forwarded-Connection"] = new JsonArray("{http.request.header.Connection}")
                    }
                }
            }
        };
        if (route.PreserveHost)
        {
            reverseProxy["headers"] = new JsonObject
            {
                ["request"] = new JsonObject
                {
                    ["set"] = new JsonObject
                    {
                        ["Host"] = new JsonArray("{http.request.host}")
                    }
                }
            };
        }
        handlers.Add(reverseProxy);

        return new JsonObject
        {
            ["@id"] = route.RouteId,
            ["match"] = new JsonArray(
                new JsonObject
                {
                    ["host"] = new JsonArray(route.HostHeader, $"{route.HostHeader}:8080")
                }),
            ["handle"] = handlers
        };
    }

    private static HttpClient BuildClient(string endpoint)
    {
        if (endpoint.StartsWith("unix://", StringComparison.OrdinalIgnoreCase))
        {
            var socketPath = endpoint["unix://".Length..];
            var handler = new SocketsHttpHandler
            {
                ConnectCallback = async (_, ct) =>
                {
                    var sock = new Socket(AddressFamily.Unix, SocketType.Stream, ProtocolType.Unspecified);
                    await sock.ConnectAsync(new UnixDomainSocketEndPoint(socketPath), ct);
                    return new NetworkStream(sock, ownsSocket: true);
                }
            };
            return new HttpClient(handler) { BaseAddress = new Uri("http://localhost"), Timeout = TimeSpan.FromSeconds(5) };
        }

        return new HttpClient { BaseAddress = new Uri(endpoint.TrimEnd('/')), Timeout = TimeSpan.FromSeconds(5) };
    }

    public void Dispose() => _client.Dispose();
}
