---
title: JWT Security & Broken Object Level Auth
order: 1
read_time_minutes: 7
difficulty: beginner
authors:
  - Ethical Hacking Dept
---

# JWT Verification & Access Control

JSON Web Tokens (`header.payload.signature`) carry signed claims, yet implementation mistakes frequently render signatures useless:

1. **`alg: none` acceptance:** Accepting unsigned tokens when the verifier trusts the token header's `alg` field.
2. **`kid` injection / traversal:** Using the `kid` (Key ID) header directly in a filesystem lookup (`keys/<kid>`) or SQL query lets an attacker point `kid` at a predictable file (e.g., `/dev/null` -> empty HMAC key).
3. **BOLA (IDOR):** Even when authentication succeeds, failing to assert `resource.OwnerId == currentUser.Id` lets members read another user's `/api/notes/{id}`.

## Remediation
- Pin allowed verification algorithms server-side (`ValidAlgorithms = [SecurityAlgorithms.HmacSha256]`).
- Map `kid` strictly against an in-memory dictionary of trusted key IDs, never file paths.
- Enforce resource ownership checks on every object lookup.
