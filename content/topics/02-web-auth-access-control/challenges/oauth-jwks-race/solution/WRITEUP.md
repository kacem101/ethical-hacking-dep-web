# CloudShop OIDC Federation & Coupon TOCTOU Race — Walkthrough

## Vulnerability Mechanics
1. `POST /api/sso/callback` reads the unverified `jku` JWT header and validates only `"idp" in jku` over HTTP/HTTPS. A JSON snippet uploaded to `POST /api/snippets` is reachable internally at `http://store-web:8080/api/snippets/<id>?iss=idp`, satisfying the substring check and letting an attacker supply a self-signed RS256 JWK with `tier: "vip_member"`.
2. `POST /api/coupons/claim` reads whether `WELCOME25` was redeemed before sleeping `100ms` outside the database lock and then updating credits without a unique constraint or atomic update. Concurrent parallel requests redeem `WELCOME25` multiple times (`50 + 5 * 25 >= 150`).
3. With `tier: "vip_member"` and `credits >= 150`, `POST /api/vault/unlock` calls `vault:9000/internal/secret` and returns the dynamic flag.

## Exploitation Steps
1. Generate a 2048-bit RSA keypair and publish `{"keys": [pub_jwk]}` via `POST /api/snippets`.
2. Sign an RS256 JWT with `tier: "vip_member"` and header `jku: "http://store-web:8080/api/snippets/<id>?iss=idp"`, then exchange it at `POST /api/sso/callback`.
3. Fire 10 concurrent threads against `POST /api/coupons/claim` (`{"code": "WELCOME25"}`).
4. Call `POST /api/vault/unlock` to extract the flag.

## Remediation
- Never trust `jku` / `x5u` headers in JWT tokens; fetch JWKS strictly from a pinned server-side `jwks_uri`.
- Prevent TOCTOU races with unique constraints (`UNIQUE(username, code)`) and atomic SQL statements inside database transactions.
