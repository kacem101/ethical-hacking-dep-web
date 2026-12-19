---
title: HTTP Wire Anatomy & Reverse Proxy Trust Boundaries
order: 1
read_time_minutes: 14
difficulty: beginner
authors:
  - Ethical Hacking Dept
---

# HTTP Wire Anatomy & Reverse Proxy Trust Boundaries

Modern web applications are almost never exposed directly to the public internet on a bare socket. Even a small service typically sits behind at least one reverse proxy, load balancer, or CDN (`Caddy`, `Nginx`, `Envoy`, `HAProxy`, `Cloudflare`). To understand why HTTP trust vulnerabilities occur, you must follow how raw bytes cross each hop.

## 1. The Wire Lifecycle & Multi-Hop Architecture

```text
[ Browser / Client ]
       |  TCP: src=203.0.113.9:51234 -> dst=edge:443
       |  HTTP: GET /dashboard HTTP/1.1
       |        Host: app.example.com
       |        X-Forwarded-For: 127.0.0.1      <-- Client-controlled!
       v
[ Edge Reverse Proxy / CDN ]  (Terminates TLS, routes by Host/Path)
       |  TCP: src=10.0.0.2:48122 -> dst=backend:8080
       |  HTTP: GET /dashboard HTTP/1.1
       |        Host: app.example.com
       |        X-Forwarded-For: 127.0.0.1, 203.0.113.9   (if blindly trusted!)
       v
[ Application Server ]  (Cannot see 203.0.113.9 unless it checks proxy headers)
```

Three critical facts govern every multi-hop HTTP architecture:

1. **The backend socket peer is always the proxy, never the end user.** Once a reverse proxy opens a fresh TCP connection to `backend:8080`, `remote_addr` inside the app equals the proxy's private IP (`10.0.0.2` or `172.x.x.x`).
2. **HTTP headers are plain metadata lines inside the same untrusted request stream.** Unless the proxy explicitly overwrites, strips, or validates specific headers at the boundary, anything sent by the caller reaches application code intact.
3. **Proxies and applications run independent URL & header parsers.** Two components reading the same request rarely interpret non-standard headers, duplicate headers, host ports, or URL normalization identically.

## 2. Where Proxy Trust Breaks

### A. Client-IP Spoofing (`X-Forwarded-For`, `Forwarded`, `X-Real-IP`)
Applications often read the *leftmost* IP in `X-Forwarded-For: a, b, c` to enforce IP allowlists, rate limits, or audit logs.
- **If the proxy trusts external `X-Forwarded-For`:** It appends the real client IP on the right (`spoofed, real_ip`), making the leftmost entry completely attacker-controlled.
- **If no proxy overwrites it (or the app is reachable directly):** An attacker sends any IP (`127.0.0.1`, `::1`, internal VPC ranges) and passes naive localhost checks.

### B. Virtual Routing & Override Headers (`Host`, `X-Original-URL`, `X-Rewrite-URL`)
Legacy IIS, Symfony, Express, and reverse-proxy stacks introduced URL override headers (`X-Original-URL`, `X-Rewrite-URL`) so middleware can reconstruct an original path after upstream rewrites.
- **The bug:** Perimeter rules (WAF or outer router) inspect the **request-target path** (`/`), whereas the backend router replaces the route using **`X-Original-URL`** *after* perimeter checks have already run.

### C. `Host` Header Ambiguity
`Host` selects virtual hosts on shared infrastructure. When application code builds absolute links (password resets, webhooks, OAuth callbacks) directly from `Host` or `X-Forwarded-Host` without allowlisting canonical domains, external callers can redirect sensitive flows to arbitrary origins.

## 3. Research & Observation Mindset

When exploring an unfamiliar web application behind a proxy:
- **Inspect response headers carefully:** Look for `Server`, `Via`, `X-Cache`, `X-Request-Id`, `Set-Cookie`, custom `X-*` headers, or discrepancies between status codes (`403` from proxy vs `404` from framework).
- **Test proxy vs backend ownership:** Does `GET /nonexistent` look like a raw reverse-proxy error page or an application JSON/HTML handler? Different error templates expose how many hops exist.
- **Search keywords:** `"RFC 9110 HTTP semantics"`, `"X-Forwarded-For leftmost vs rightmost"`, `"Nginx reverse proxy proxy_set_header"`, `"X-Original-URL routing bypass"`.

## 4. Defensive Engineering Checklist

1. **Enforce strict trusted-proxy boundaries:** Configure proxies so untrusted external peers have forwarding headers stripped/replaced (`trusted_proxies` scoped strictly to known upstream LB CIDRs).
2. **Parse from the right, not the left:** Backend code (such as ASP.NET Core `ForwardedHeadersOptions` or Go/Python middleware) should peel off *only* known trusted proxy IPs from the right side of `X-Forwarded-For`.
3. **Authorize inside the final handler:** Never enforce access control solely at the perimeter URL filter; bind permissions to authenticated identity inside the handler consuming the normalized route.
4. **Disable framework URL-override headers** unless explicitly required by a stripped downstream proxy.

## 5. Further Reading & External References

- **RFC 9110 — HTTP Semantics (Sections 7 & 11):** https://www.rfc-editor.org/rfc/rfc9110
- **RFC 7239 — Forwarded HTTP Extension:** https://www.rfc-editor.org/rfc/rfc7239
- **MDN — Proxy & Forwarding Headers (`X-Forwarded-For`, `Forwarded`):** https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Forwarded-For
- **PortSwigger Web Security Academy — Host Header Vulnerabilities:** https://portswigger.net/web-security/host-header
- **OWASP HTTP Headers Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html
