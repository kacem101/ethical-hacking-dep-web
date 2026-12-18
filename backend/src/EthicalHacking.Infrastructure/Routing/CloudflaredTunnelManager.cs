using System.Diagnostics;
using System.Text.RegularExpressions;
using EthicalHacking.Core.Interfaces;
using EthicalHacking.Core.Options;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace EthicalHacking.Infrastructure.Routing;

public sealed partial class CloudflaredTunnelManager(
    IOptions<TunnelOptions> tunnelOptions,
    IOptions<RangeOptions> rangeOptions,
    ILogger<CloudflaredTunnelManager> logger) : ITunnelManager, IDisposable
{
    private readonly TunnelOptions _tunnelOpts = tunnelOptions.Value;
    private readonly RangeOptions _rangeOpts = rangeOptions.Value;
    private readonly SemaphoreSlim _lock = new(1, 1);
    private Process? _quickProcess;
    private string? _quickUrl;
    private string _quickTarget = string.Empty;

    [GeneratedRegex(@"https://[a-z0-9-]+\.trycloudflare\.com", RegexOptions.IgnoreCase)]
    private static partial Regex QuickTunnelUrlRegex();

    public Task<TunnelStatus> GetStatusAsync(CancellationToken ct)
    {
        if (!string.IsNullOrWhiteSpace(_tunnelOpts.CloudflareTunnelToken))
        {
            return Task.FromResult(new TunnelStatus(
                Key: "named-tunnel",
                Mode: "NamedTunnel",
                IsRunning: true,
                PublicUrl: $"https://*.labs.{_rangeOpts.LabDomain}",
                TargetUrl: $"http://eh-caddy:{_rangeOpts.ProxyPort}",
                ProcessId: null));
        }

        var alive = _quickProcess is { HasExited: false };
        return Task.FromResult(new TunnelStatus(
            Key: "quick-fallback",
            Mode: "QuickTunnelFallback",
            IsRunning: alive,
            PublicUrl: alive ? _quickUrl : null,
            TargetUrl: _quickTarget,
            ProcessId: alive ? _quickProcess?.Id : null));
    }

    public async Task<TunnelStatus> StartQuickFallbackAsync(string targetUrl, CancellationToken ct)
    {
        if (!_tunnelOpts.EnableQuickTunnelFallback)
        {
            throw new InvalidOperationException("QuickTunnelFallback is disabled; configure Tunnel:EnableQuickTunnelFallback=true or use NamedTunnel.");
        }

        await _lock.WaitAsync(ct);
        try
        {
            if (_quickProcess is { HasExited: false })
            {
                return await GetStatusAsync(ct);
            }

            var psi = new ProcessStartInfo
            {
                FileName = "cloudflared",
                RedirectStandardError = true,
                RedirectStandardOutput = true,
                UseShellExecute = false,
                CreateNoWindow = true
            };
            psi.ArgumentList.Add("tunnel");
            psi.ArgumentList.Add("--no-autoupdate");
            psi.ArgumentList.Add("--url");
            psi.ArgumentList.Add(targetUrl);

            var proc = Process.Start(psi) ?? throw new InvalidOperationException("Failed to start cloudflared process.");
            _quickProcess = proc;
            _quickTarget = targetUrl;
            _quickUrl = null;

            using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
            timeoutCts.CancelAfter(TimeSpan.FromSeconds(15));

            while (!timeoutCts.IsCancellationRequested && !proc.HasExited)
            {
                var line = await proc.StandardError.ReadLineAsync(timeoutCts.Token);
                if (line is null) break;
                var match = QuickTunnelUrlRegex().Match(line);
                if (match.Success)
                {
                    _quickUrl = match.Value;
                    logger.LogInformation("Started single-user Quick Tunnel fallback at {Url}", _quickUrl);
                    break;
                }
            }

            return await GetStatusAsync(ct);
        }
        finally
        {
            _lock.Release();
        }
    }

    public async Task StopQuickFallbackAsync(CancellationToken ct)
    {
        await _lock.WaitAsync(ct);
        try
        {
            if (_quickProcess is { HasExited: false })
            {
                _quickProcess.Kill(entireProcessTree: true);
                await _quickProcess.WaitForExitAsync(ct);
            }
            _quickProcess?.Dispose();
            _quickProcess = null;
            _quickUrl = null;
            _quickTarget = string.Empty;
        }
        finally
        {
            _lock.Release();
        }
    }

    public void Dispose()
    {
        try
        {
            if (_quickProcess is { HasExited: false })
            {
                _quickProcess.Kill(entireProcessTree: true);
            }
            _quickProcess?.Dispose();
        }
        catch
        {
            // Best-effort cleanup on shutdown.
        }
    }
}
