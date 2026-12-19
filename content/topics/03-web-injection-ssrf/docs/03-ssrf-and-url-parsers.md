---
title: SSRF Architecture, URL Parser Differentials & Network Validation
order: 3
read_time_minutes: 14
difficulty: intermediate
authors:
  - Ethical Hacking Dept
---

# SSRF Architecture, URL Parser Differentials & Network Validation

Server-Side Request Forgery (SSRF) happens when an attacker steers server-originated outbound requests (webhooks, link previews, PDF generators, image fetchers) toward private networks, loopback services, or cloud metadata endpoints.

## 1. Why Naive URL Filters Fail (`Parse != Connect`)

Most broken SSRF protections inspect a URL *string* before calling an HTTP client (`urllib`, `requests`, `fetch`, `curl`):

```text
User Input -> [ 1. urllib.parse() / regex host check ] -> passes string check!
           -> [ 2. HTTP client resolves DNS / follows 302 Redirect ] -> hits 10.x / 127.0.0.1!
```

This **Check-vs-Connect Split** creates four classic bypass families:
1. **HTTP Redirection Chains (`301` / `302` / `307`):** The initial URL resolves to an allowed host (`store-web` or external callback), which replies `302 Location: http://127.0.0.1:9000/secret`. Auto-following HTTP clients connect to the forbidden destination without re-running the URL filter.
2. **Alternative IP Representations:** String checks for `127.0.0.1` or `169.254.169.254` miss integer DWORD (`http://2130706433`), hexadecimal (`0x7f000001`), octal (`0177.0.0.1`), shorthand (`127.1`), or IPv6-mapped IPv4 (`http://[::ffff:127.0.0.1]`) parsed by `getaddrinfo()`.
3. **RFC 3986 Authority Ambiguity:** Different parsers disagree on userinfo (`http://allowed.com@evil.internal/`), backslash normalization (`http://allowed.com\@evil.internal/`), and duplicate ports.
4. **DNS Rebinding (TOCTOU):** First DNS lookup returns a public IP during validation; milliseconds later, TTL=0 causes the HTTP client's second lookup to resolve to `10.0.0.1`.

## 2. Research & Observation Mindset

When you encounter a URL-taking parameter (`url`, `webhook`, `avatar_url`, `callback`, `next`):
- Probe harmlessly how error messages change across invalid schemes (`file://`), unresolvable domains, connection timeouts, and blocked host errors (`"Host not allowed"` vs `"Connection refused"`).
- Search for **redirect endpoints** or **JSON/file-hosting endpoints** elsewhere in the same app that might bridge an allowlisted domain to an internal hop.
- **Search keywords:** `"RFC 3986 URI authority ambiguity"`, `"SSRF bypass IP representations"`, `"SSRF HTTP redirect bypass"`, `"Orange Tsai A New Era of SSRF"`.

## 3. Defense-in-Depth Architecture

1. **Resolve once, connect to the verified IP:** Resolve DNS -> verify every returned IP via `ipaddress` (reject private, loopback, link-local `169.254.0.0/16`, multicast, unspecified) -> pin that exact IP inside the socket connect hook rather than letting the HTTP client re-resolve DNS.
2. **Disable automatic redirects** (or re-validate every hop before following `Location`).
3. **Restrict protocols explicitly** to `https://` (or `http://` when required) and enforce network egress firewalling (`internal: true` subnets or Kubernetes `NetworkPolicy` blocking private CIDR egress from web-tier pods).

## 4. Further Reading & External References

- **RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax:** https://www.rfc-editor.org/rfc/rfc3986
- **OWASP Server-Side Request Forgery Prevention Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- **PortSwigger Web Security Academy — SSRF:** https://portswigger.net/web-security/ssrf
- **Orange Tsai — "A New Era of SSRF" (URL Parser Research):** https://www.blackhat.com/docs/us-17/thursday/us-17-Tsai-A-New-Era-Of-SSRF-Exploiting-URL-Parser-In-Trending-Programming-Languages.pdf
