---
title: HTTP Caching Internals, Hop-by-Hop Headers & Request Framing
order: 3
read_time_minutes: 16
difficulty: intermediate
authors:
  - Ethical Hacking Dept
---

# HTTP Caching Internals, Hop-by-Hop Headers & Request Framing

Once you look past single request-response pairs, many real-world web vulnerabilities stem from **shared state (caches)** or **byte-stream interpretation mismatches** between proxies and upstream application servers.

## 1. How HTTP Caches Compute Keys (and How They Break)

A reverse-proxy cache or CDN improves performance by storing one user's HTTP response and serving it to subsequent users whose request produces the same **cache key**.

```text
Incoming Request:
  GET /account/profile/theme.css HTTP/1.1
  Host: app.example.com
  Cookie: session=admin_secret

  [ Edge Cache ]
    Key rule: (scheme, host, path)  <-- Path ends in .css -> CACHES RESPONSE!
    Miss -> forwards to Origin -> Origin authenticates cookie & ignores "/theme.css"
    Stores admin's private HTML/JSON under key "https://app.example.com/account/profile/theme.css"
```

### Cache Deception vs Cache Poisoning
- **Web Cache Deception:** A cache decides *whether* to store a response using naive URL heuristics (extensions like `.css`, `.js`, `.ico`, or path normalization differences with the origin), storing a victim's private dynamic response under a public-looking URL.
- **Web Cache Poisoning:** The application incorporates **unkeyed inputs** (`X-Forwarded-Host`, `X-Forwarded-Scheme`, unkeyed cookies/headers) into a cacheable response. Poisoning the cache once serves attacker-controlled links or scripts to every user who fetches that resource.

**What to observe in traffic:** Look for `X-Cache: HIT / MISS`, `Age`, `CF-Cache-Status`, `Cache-Control`, and `Vary`. Probe whether appending path suffixes (`/endpoint/anything.css`, `/endpoint%2ftest.js`, matrix params `;foo.css`) alters routing at the origin while still triggering cache storage at the edge.

## 2. RFC 9110 Hop-by-Hop Headers & The `Connection` Trap

HTTP distinguishes between:
- **End-to-end headers:** Intended for the final recipient (`Host`, `Authorization`, `Content-Type`).
- **Hop-by-hop headers:** Intended *only* for the immediate transport link (`Connection`, `Keep-Alive`, `TE`, `Transfer-Encoding`, `Upgrade`).

Under **RFC 9110 Section 7.6.1**, any header name listed inside the `Connection` header **must be stripped by the proxy** before forwarding upstream:

```http
GET /api/private HTTP/1.1
Host: gateway.local
Connection: close, X-Forwarded-For, X-Internal-Block
```

**Why this breaks security boundaries:**
Suppose a proxy appends internal security headers (`X-Forwarded-For`, `X-Auth-Verified`, `X-Gateway-Block`) **early** in request processing, and later honors the caller's `Connection` list before sending upstream. Any client-named header listed in `Connection` gets deleted mid-flight!
- Removing `X-Forwarded-For` bypasses downstream IP allowlists.
- Removing a proxy-injected restriction marker (`X-Gatekeeper-Deny` / rate-limit context) disables downstream enforcement.

## 3. HTTP/1.1 Framing, CRLF Injection & Request Smuggling

HTTP/1.1 relies on text delimiters (`\r\n`) and framing headers (`Content-Length` and `Transfer-Encoding: chunked`) over persistent keep-alive TCP sockets:
- **CL.TE / TE.CL Smuggling:** When proxy and backend disagree on whether `Content-Length` or `Transfer-Encoding` defines message length, trailing bytes of request #1 become the prefix of request #2 on the shared backend socket.
- **Internal CRLF / Request-Line Desync:** When a frontend service constructs an internal HTTP request by concatenating user input unescaped into a downstream path or header (`GET /render/{id} HTTP/1.1`), injecting `\r\n` splits one upstream HTTP request into **two**, smuggled directly inside a trusted internal hop.

## 4. Defensive Engineering Controls

1. **Key caches explicitly and honor `Cache-Control: no-store, private`:** Never decide cacheability from URL suffixes alone; require explicit origin `Cache-Control: public` headers and include `Vary` for every header read by backend logic.
2. **Enforce strict canonical path routing:** Reject unexpected trailing segments with `404` rather than letting route handlers silently strip unknown extensions.
3. **Strip caller `Connection` headers *before* injecting trusted proxy headers:** Internal metadata headers added by an edge gateway must never be eligible for hop-by-hop removal.
4. **Use structured HTTP client APIs** (explicit path encoding and header validation rejecting `\r`, `\n`, `\x00`) rather than string-templated sockets or raw header concatenation.

## 5. Further Reading & External References

- **RFC 9110 Section 7.6 — Connections & Hop-by-Hop Header Fields:** https://www.rfc-editor.org/rfc/rfc9110#section-7.6
- **RFC 9111 — HTTP Caching:** https://www.rfc-editor.org/rfc/rfc9111
- **RFC 9112 — HTTP/1.1 Message Syntax & Framing:** https://www.rfc-editor.org/rfc/rfc9112
- **PortSwigger Web Security Academy — Web Cache Deception & Cache Poisoning:** https://portswigger.net/web-security/web-cache-deception
- **PortSwigger Web Security Academy — HTTP Request Smuggling:** https://portswigger.net/web-security/request-smuggling
- **Nathan Davison — Abusing HTTP Hop-by-Hop Request Headers:** https://nathandavison.com/blog/abusing-http-hop-by-hop-request-headers
