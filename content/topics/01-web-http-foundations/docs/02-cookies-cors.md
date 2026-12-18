---
title: Browser Trust Boundaries — Cookies, SOP & CORS
order: 2
read_time_minutes: 12
difficulty: beginner
authors:
  - Ethical Hacking Dept
---

# Browser Trust Boundaries — Cookies, Same-Origin Policy & CORS

Understanding client-side web security begins with understanding what a **browser protects automatically** and what an application developer accidentally **relaxes**.

## 1. Origin vs Site: Two Different Security Models

| Concept | Definition | Used By |
|---|---|---|
| **Origin** | `(scheme, host, port)` exact tuple — e.g. `https://app.example.com:443` | Same-Origin Policy (DOM reads, `fetch()` reads, `localStorage`, CORS) |
| **Site** | `(scheme, eTLD+1)` — e.g. `https://example.com` matches `https://api.example.com` | Cookie sending (`SameSite=Lax` / `Strict` / `None`) |

**Why this distinction matters:** `sub.example.com` and `api.example.com` are **cross-origin** (SOP blocks JavaScript from reading across them without CORS), yet they are **same-site** (cookies marked `SameSite=Lax` are still sent between subdomains!).

## 2. How CORS Actually Works Under the Hood

The Same-Origin Policy (SOP) prevents JavaScript on `https://evil.example` from **reading** responses fetched from `https://bank.example`, even though simple requests (`GET`, form `POST`) might still reach the server. CORS uses server response headers to selectively relax SOP read restrictions:

```text
Browser on https://evil.example -> fetch("https://api.target.com/me", { credentials: "include" })
  1. Simple GET sent WITH target.com cookies (if SameSite permits)
  2. Server responds:
       Access-Control-Allow-Origin: https://evil.example
       Access-Control-Allow-Credentials: true
  3. Browser checks: Allow-Origin matches caller AND != "*" with Credentials?
       -> YES: JS on evil.example reads target user's private JSON response!
```

### Three Classic CORS Implementation Bugs
1. **Arbitrary `Origin` reflection + `Credentials: true`:** Echoing whatever `Origin` header arrived because a framework helper blindly mirrors `req.headers.origin`.
2. **Broken prefix/suffix regexes:** Matching `origin.endswith("target.com")` allows `evil-target.com`, while `origin.startswith("https://target.com")` allows `https://target.com.evil.net`.
3. **Trusting `Origin: null`:** Sandboxed `<iframe>` (`sandbox="allow-scripts"`) and local `file://` contexts emit `Origin: null`. Whitelisting `"null"` lets any website spin up a sandboxed iframe and read credentialed endpoints.

## 3. Cookie Scoping & Session Resilience

Cookies carry critical flags that enforce distinct defenses:
- **`HttpOnly`:** Prevents JavaScript (`document.cookie`) from reading session secrets if XSS occurs.
- **`Secure`:** Restricts transmission to TLS (`https://`); prevents network sniffing downgrades.
- **`SameSite=Lax | Strict | None`:** Controls cross-site automatic credential attachment (primary defense against classic CSRF).
- **`__Host-` Cookie Prefix:** Guarantees the browser rejects the cookie unless `Secure` is set, `Path=/`, and **no `Domain` attribute** is given (blocking sibling subdomain cookie-tossing).

## 4. Mindset: Observing Client & Header Contracts

When auditing a web frontend/API pair:
- Test cross-origin behavior by sending `Origin: https://attacker.example`, `Origin: https://target.com.attacker.example`, and `Origin: null` while watching `Access-Control-*` headers and `Vary: Origin`.
- Inspect `Set-Cookie` attributes in DevTools / raw HTTP responses; verify whether state-changing APIs require anti-CSRF custom headers (`Authorization: Bearer`, `X-CSRF-Token`) instead of relying solely on cookies.

## 5. Further Reading & External References

- **MDN — Same-Origin Policy:** https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy
- **MDN — Cross-Origin Resource Sharing (CORS):** https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS
- **WHATWG Fetch Standard (CORS Protocol):** https://fetch.spec.whatwg.org/#http-cors-protocol
- **RFC 6265bis — Cookies & Prefixes (`__Host-`, `SameSite`):** https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/
- **PortSwigger Web Security Academy — CORS:** https://portswigger.net/web-security/cors
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
