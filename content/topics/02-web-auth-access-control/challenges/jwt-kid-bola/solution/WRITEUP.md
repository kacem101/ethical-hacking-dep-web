# JWT Kid Confusion & BOLA — Walkthrough

## Concept & Root Cause
`verify_jwt` joins the attacker-controlled `kid` JWT header directly onto `/app/keys` (`Path("/app/keys") / kid`). Because `/dev/null` exists on every Linux container and returns `b""` (empty key), an attacker can sign an arbitrary `role: "admin"` JWT using an empty HMAC key `b""` with `"kid": "../../dev/null"`.

## Exploitation Steps
1. Forge a token with header `{"alg":"HS256","typ":"JWT","kid":"../../dev/null"}` and payload `{"sub":"1001","role":"admin"}` signed with HMAC-SHA256 key `""`.
2. Send `Authorization: Bearer <forged_jwt>` to `GET /vault/1001`.

## Remediation
Validate `kid` against an explicit dictionary of known key identifiers (`ALLOWED_KEYS = {"default.key": ...}`) and enforce strict role + ownership checks before serving vault objects.
