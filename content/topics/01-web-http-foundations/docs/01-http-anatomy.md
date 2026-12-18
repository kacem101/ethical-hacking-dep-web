---
title: HTTP Anatomy & Proxy Headers
order: 1
read_time_minutes: 6
difficulty: beginner
authors:
  - Ethical Hacking Dept
---

# HTTP Anatomy & Proxy Trust Boundaries

Modern web applications almost never sit directly on the public internet. Instead, client traffic passes through CDNs, load balancers, or reverse proxies (Caddy, Nginx, Envoy) before reaching the backend app.

## Why Header Trust Breaks

Proxies attach metadata headers such as:
- `X-Forwarded-For` / `Forwarded`: indicates client IP.
- `X-Original-URL` / `X-Rewrite-URL`: used by some frameworks to rewrite paths.
- `Host`: selects virtual hosts or constructs password-reset links.

When a backend blindly trusts client-supplied values for these headers without verifying the immediate TCP peer is a trusted proxy, attackers can spoof localhost IPs (`127.0.0.1`) or bypass path-based ACLs!

## Defense Checklist

1. Strip or overwrite `X-Original-URL` / `X-Rewrite-URL` at the edge reverse proxy.
2. Only read `X-Forwarded-For` from explicitly configured trusted proxy CIDRs (`ForwardedHeadersOptions` in ASP.NET Core).
3. Enforce path authorization inside route handlers, not just perimeter WAF/proxy path rules.
