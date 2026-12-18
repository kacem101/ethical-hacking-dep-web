# CipherDocs Audit Vault — Walkthrough

## Vulnerability Mechanics
1. **Second-Order SQL Injection (`ORDER BY`):** `POST /api/workspaces` safely stores `sortPref` via bound parameters, yet `GET /api/audit/report` formats the stored `sort_pref` directly into an `ORDER BY` clause. Using `CASE WHEN (...) THEN id ELSE ABS(-9223372036854775808) END` creates a deterministic HTTP `200` vs `400` SQLite overflow boolean oracle to discover `kms_vault_tickets` and extract `token_hex`.
2. **AES-CBC PKCS#7 Padding Oracle:** `POST /api/tickets/exchange` decrypts AES-CBC and calls `PKCS7.unpadder()` *before* checking any MAC/authentication tag or parsing JSON, returning `"Decryption padding error"` vs `"Corrupt ticket JSON"` / `"Ticket session nonce mismatch"`.
3. **Combined Recovery & Forgery:** Because the server requires the matching random `BOOT_NONCE` (`n`) inside the admin export ticket (`{"r":"kms_root","o":"export","n":"<nonce>"}`), attackers first decrypt the leaked viewer ticket's second block via the padding oracle to obtain `n`, then encrypt a forged 3-block privileged ticket backward block-by-block to invoke `kms-signer:9000`.

## Remediation
- Restrict dynamic `ORDER BY` clauses using an explicit server-side allowlist of column identifiers.
- Replace raw AES-CBC + PKCS#7 error branching with authenticated encryption (**AEAD** such as `AES-256-GCM`), and return one uniform generic rejection message for all malformed or unauthorized tokens.
