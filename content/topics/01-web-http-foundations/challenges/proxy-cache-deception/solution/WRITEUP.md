# CDN Cache Key & Origin Routing Confusion — Walkthrough

## Vulnerability Mechanics
1. `cdn-cache` caches any `200 OK` `GET` response whose URL path ends with `.css`, `.js`, `.png`, `.svg`, or `.ico`, ignoring the origin's `Cache-Control: no-store` header and ignoring user cookies in the cache key.
2. `origin` matches `/api/account/me` by prefix (`path.startswith("/api/account/me/")`) instead of returning `404` for unexpected subpaths.
3. Submitting a deceptive path such as `/api/account/me/glitch.css` to `POST /support/report` causes `ops-bot` to fetch that URL through `cdn-cache` using `ops-admin`'s session cookie, storing `ops-admin`'s `apiKey` in the shared edge cache.

## Exploitation Steps
1. Verify cacheable path confusion: `GET /api/account/me/probe.css` returns `X-Cache: MISS` then `X-Cache: HIT`.
2. Report a fresh unique cacheable path (`POST /support/report` with `{"path": "/api/account/me/ops-capture-42.css"}`).
3. Fetch `GET /api/account/me/ops-capture-42.css` unauthenticated (`X-Cache: HIT`) and read `ops-admin`'s `apiKey`.
4. Authenticate to `GET /api/admin/audit-vault` with `X-Admin-Key: <apiKey>` to obtain the flag.

## Remediation
- Never cache responses based solely on URL file extensions; respect `Cache-Control: no-store, private` from the origin.
- Reject non-canonical trailing path segments on API routes with `404 Not Found`.
