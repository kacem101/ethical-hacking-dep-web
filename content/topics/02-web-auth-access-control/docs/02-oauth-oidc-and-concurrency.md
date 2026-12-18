---
title: OAuth2, OIDC Discovery & Concurrency Race Conditions
order: 2
read_time_minutes: 15
difficulty: intermediate
authors:
  - Ethical Hacking Dept
---

# OAuth 2.0 / OIDC Federation & Concurrency Race Conditions

Authentication flows rarely live inside one isolated login endpoint. Federated identity (`OAuth 2.0` / `OpenID Connect`) introduces cross-service trust boundaries, while financial or quota-sensitive workflows introduce **time-of-check to time-of-use (TOCTOU)** concurrency windows.

## 1. OIDC Federation, JWKS & `redirect_uri` Pitfalls

In an OIDC flow, a Relying Party (`store-web`) discovers identity provider keys via `/.well-known/openid-configuration` -> `jwks_uri`, and exchanges authorization grants for signed `id_token` JWTs.

```text
[ Client ] --(1. login)--> [ OIDC IdP ]
   ^                           |
   |<--(2. code/token redirect)|
   |
   +--(3. token/callback)--> [ App Backend ] --(4. fetches JWKS)--> [ Key Endpoint ]
```

Critical failure modes in federation:
- **Loose `jku` / `jwks_uri` origin validation:** Validating `jku` with substring containment (`"idp.internal" in url`), weak regexes lacking end-of-host anchors, or open redirects lets an attacker host their own public JWK on a seemingly allowed domain (even via an app's own public JSON upload/snippet route!).
- **Open `redirect_uri` matching:** Prefix matching `redirect_uri.startswith("https://app.example/cb")` leaks codes/tokens via path traversal or open redirectors hosted under the same prefix.
- **Missing `state` / PKCE binding:** Lets attackers execute login CSRF or intercept authorization codes.

## 2. How HTTP Race Conditions (TOCTOU) Happen

Non-atomic read-modify-write sequences create a concurrency window whenever two requests pass a guard check before either commits the deduction:

```text
Request A (Thread 1):  SELECT balance -> 100  (passes check: >= 100)
Request B (Thread 2):  SELECT balance -> 100  (passes check: >= 100!)
Request A (Thread 1):  UPDATE balance = balance - 100; GRANT COUPON/ITEM
Request B (Thread 2):  UPDATE balance = balance - 100; GRANT COUPON/ITEM  <-- Double spend!
```

Even with SQLite/PostgreSQL ACID transactions, the default `READ COMMITTED` isolation level or non-atomic multi-query steps (`check -> sleep/HTTP/compute -> update`) leave sub-millisecond windows that concurrent HTTP/1.1 or HTTP/2 multiplexed requests hit reliably.

## 3. Research & Discovery Mindset

- **For federated auth:** Look for `/.well-known/openid-configuration`, client JS login handlers, URL query parameters containing `redirect_uri`, `state`, `token`, or JWT headers (`jku`, `x5u`, `iss`). Ask: *"Where does this backend fetch keys from, and can I influence any JSON served on an allowed host?"*
- **For business logic & limits:** Look for one-time actions (`redeem`, `transfer`, `apply-coupon`, `vote`). Ask: *"If 20 requests arrive in the same millisecond before the DB row updates, what invariant breaks?"*
- **Search keywords:** `"RFC 6749 OAuth 2.0 redirect URI validation"`, `"OpenID Connect JWKS verification"`, `"TOCTOU race condition single packet attack"`, `"PostgreSQL SELECT FOR UPDATE vs READ COMMITTED"`.

## 4. Defensive Engineering Patterns

1. **Never fetch `jku` / `x5u` dynamically** in resource servers; pin trusted `jwks_uri` endpoints via static deployment configuration.
2. **Use atomic conditional SQL updates or row locking:**
   ```sql
   UPDATE wallets SET balance = balance - :cost WHERE user_id = :id AND balance >= :cost;
   ```
   Verify `rows_affected == 1` before issuing credits or unlocking assets, and back one-time tokens with `UNIQUE` DB constraints rather than pre-checks in application code.

## 5. Further Reading & External References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** https://www.rfc-editor.org/rfc/rfc6749
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** https://www.rfc-editor.org/rfc/rfc9700
- **OpenID Connect Core 1.0 Specification:** https://openid.net/specs/openid-connect-core-1_0.html
- **PortSwigger Web Security Academy — Race Conditions:** https://portswigger.net/web-security/race-conditions
- **OWASP Business Logic Vulnerabilities:** https://owasp.org/www-community/vulnerabilities/Business_logic_vulnerability
