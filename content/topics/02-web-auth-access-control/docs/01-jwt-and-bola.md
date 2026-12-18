---
title: JWT Verification Internals, Mass Assignment & Object Authorization
order: 1
read_time_minutes: 14
difficulty: beginner
authors:
  - Ethical Hacking Dept
---

# JWT Verification Internals, Mass Assignment & Access Control

Authentication (`AuthN`) and Authorization (`AuthZ`) are separate subsystems. A cryptographically valid token only answers *who signed an assertion*—never whether the requester owns a resource or was allowed to set internal model properties.

## 1. How a JWS/JWT Is Verified (Step by Step)

A JSON Web Token (`header.payload.signature`) encodes three Base64URL segments:

```text
eyJhbGciOiJIUzI1NiIsImtpZCI6ImtleS0xIn0 . eyJzdWIiOiI0MiIsInJvbGUiOiJtZW1iZXIifQ . <HMAC/RSA sig>
└────────────── Header ───────────────┘   └─────────────── Claims ──────────────┘
```

During verification, an application **must** resolve the verification key and algorithm *independently* of untrusted header assertions. Common implementation failures break this invariant:

1. **`alg: none` or Unconstrained Algorithm Selection:** Reading `header.alg` to dispatch verification lets an attacker swap `RS256` (asymmetric) for `HS256` (symmetric) signed with the server's *public key*, or pass `alg: none` with an empty signature.
2. **Untrusted `kid` Lookups:** Treating the header's `kid` (Key ID) as a filesystem path or SQL parameter lets callers traverse to predictable OS files or inject crafted keys.
3. **Header Key URLs (`jku`, `x5u`, embedded `jwk`):** Fetching external JWKS URLs from token headers fails whenever URL validation uses fragile substring or prefix rules (`startsWith("https://idp.internal")` or improper hostname parsing) or trusts user-uploaded JSON endpoints on the same origin.

## 2. Broken Object Level Authorization (BOLA / IDOR)

Even when a JWT signature is 100% genuine, handlers frequently authenticate *the caller* (`claims.sub`) and then query *any object* by request ID:

```python
# VULNERABLE: Checks token validity, ignores resource ownership
record = db.get_vault(vault_id)
return jsonify(record)
```

Every object read, mutation, or export endpoint must enforce ownership or tenant scope **at the query or policy boundary** (`WHERE id = :id AND owner_id = :current_user`).

## 3. Mass Assignment & Nested State Binding

Modern REST and JSON APIs bind partial JSON bodies directly onto domain objects or database update dictionaries (`PATCH /api/profile`). Even when developers write a superficial denylist (`if "role" in payload: reject`), deeper or companion properties frequently slip through:
- Nested permission arrays (`scopes`, `permissions`, `capabilities`)
- Tenant bindings (`org_id`, `tenant_slug`)
- Internal flags (`is_verified`, `tier`, `billing_exempt`)

Furthermore, if frontend JavaScript computes or stores weak client-side request tokens or deterministic export signatures, inspecting browser JS bundles often exposes undocumented fields and trust assumptions.

## 4. Mindset: Inspecting Identity Flows

When testing auth & access control on a target app:
- Decode issued JWTs (header + payload, without guessing secrets) and examine every header field (`alg`, `kid`, `jku`, `typ`) and claim (`sub`, `role`, `org`, `scope`).
- Read loaded client-side `.js` scripts and inspect `PATCH`/`PUT` API errors to see which model attributes are serialized back to the UI vs accepted in partial updates.
- Search keywords: `"RFC 7515 JWS header parameters"`, `"RFC 8725 JWT best current practices"`, `"OWASP API1 BOLA"`, `"OWASP Mass Assignment Cheat Sheet"`.

## 5. Defensive Engineering Controls

1. **Pin verification algorithms server-side** (`ValidAlgorithms = ["HS256"]` or `"EdDSA"`, never read `alg` from untrusted input).
2. **Allowlist explicit `kid -> Key` maps in memory** and reject arbitrary URLs in `jku` / `x5u` / inline `jwk`.
3. **Bind incoming DTOs strictly to allowlisted fields**; reject or drop unknown JSON keys (`additionalProperties: false` / explicit update structs).
4. **Enforce tenant and object authorization centrally** inside domain queries, including background exports and secondary routes.

## 6. Further Reading & External References

- **RFC 7519 — JSON Web Token (JWT):** https://www.rfc-editor.org/rfc/rfc7519
- **RFC 8725 — JSON Web Token Best Current Practices:** https://www.rfc-editor.org/rfc/rfc8725
- **OWASP API Security Top 10 (API1 BOLA & API3 Broken Object Property Level Auth):** https://owasp.org/API-Security/editions/2023/en/0x11-t10/
- **OWASP Mass Assignment Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html
- **PortSwigger Web Security Academy — JWT Attacks:** https://portswigger.net/web-security/jwt
