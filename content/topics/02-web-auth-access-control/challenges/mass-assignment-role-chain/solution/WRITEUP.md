# TeamVault Multi-Tenant Profile & Export Chain — Walkthrough

## Vulnerability Mechanics
1. Frontend JavaScript (`/static/app.js` and `/static/export-client.js`) reveals `PATCH /api/v2/profile`, `GET /api/v2/workspaces`, `GET /api/v2/orgs/<slug>/export`, and the client-side `X-Export-Sig` SHA-256 algorithm (`sha256("tv:" + slug + ":export-v2")`).
2. `PATCH /api/v2/profile` uses an incomplete denylist blocking `role`, `isAdmin`, and `username`, yet merges arbitrary JSON attributes (`scopes`) into the stored user profile.
3. `/api/v2/orgs/<slug>/export` checks `org:export` scope and client-reproducible `X-Export-Sig` without checking whether the caller actually belongs to the requested tenant `<slug>` (`BOLA`).

## Exploitation Steps
1. Register a member account at `POST /api/v2/auth/register`.
2. Send `PATCH /api/v2/profile` with `{"scopes": ["org:read", "org:export"]}`.
3. Compute `X-Export-Sig = sha256("tv:security-ops:export-v2")`.
4. Call `GET /api/v2/orgs/security-ops/export` with the Bearer token and `X-Export-Sig` to extract the flag.

## Remediation
- Enforce strict DTO allowlisting (`{"displayName"}`) on profile updates rather than denylisting field names.
- Never treat public client-side hashes as cryptographic authorization; derive tenant ownership server-side from authenticated membership records.
