---
title: SQL Engines, Query ASTs & Second-Order Injection
order: 1
read_time_minutes: 15
difficulty: beginner
authors:
  - Ethical Hacking Dept
---

# SQL Engines, Query ASTs & Second-Order Injection

SQL Injection happens whenever an application blurs the boundary between **program syntax (the SQL AST)** and **user data (literal values)**. To reason through SQL bugs without guessing payloads blindly, understand what the database engine actually compiles.

## 1. How a Database Compiles vs Parameterizes Queries

When executing SQL, a relational engine runs two distinct phases:

```text
String Concatenation:
  "SELECT id, title FROM items WHERE category = '" + user_input + "'"
    -> Parser sees ONE raw SQL string; quotes break out of string literal into AST!

Parameterized / Prepared Statement:
  "SELECT id, title FROM items WHERE category = ?", [user_input]
    -> Step 1: SQL parser compiles AST with a typed placeholder node (`?`)
    -> Step 2: Runtime binds `user_input` strictly as a scalar value AFTER parsing
```

**Why naive escaping or word filters fail:**
- Numeric contexts (`WHERE id = ` or `LIMIT ` or `ORDER BY`) do not require single quotes (`'`) at all.
- Blocking keywords like `SELECT` or `UNION` misses case variations, SQLite/Postgres string functions, `CASE WHEN` boolean expressions, or subquery contexts inside `ORDER BY` / `HAVING`.

## 2. Injection Inference Techniques (How Attackers Measure What Happens)

1. **In-Band (`UNION SELECT`):** When results from the query render directly in HTML or JSON, `UNION` appends rows from another table if column counts match (`ORDER BY 1..N` or `NULL` probing). On SQLite, `sqlite_master` holds the exact table DDL (`SELECT sql FROM sqlite_master`); on PostgreSQL, `information_schema.tables` and `information_schema.columns` expose schema metadata.
2. **Error-Based:** Verbose database syntax or type-cast errors expose parser state or extracted expressions directly.
3. **Boolean Blind:** When an endpoint returns only subtle behavioral shifts (`200 Found` vs `404`, non-empty list vs empty list, `ORDER BY CASE WHEN (...)` altering sort order), bit-by-bit / character-by-character binary search (`SUBSTR`, `UNICODE`) infers every byte silently.
4. **Second-Order SQL Injection:** Data stored safely via parameterized `INSERT` during step A (such as a profile field, report preset, or sort preference) is later read back from the database and concatenated unescaped into a background query or report builder during step B.

## 3. Research & Observation Mindset

- Observe whether filtering inputs with `'`, `''`, `--`, or arithmetic (`1+1` vs `2`) alters row counts, sorting, or error status codes.
- Remember: **placeholders (`?`, `$1`) only bind scalar values** — SQL engines *cannot* bind table names, column names, or sort directions (`ORDER BY`). Dynamic sorting or columns must always map through an explicit server-side allowlist.
- **Search keywords:** `"SQLite sqlite_master schema discovery"`, `"PostgreSQL parameterized vs ORDER BY injection"`, `"Boolean blind SQL injection binary search"`, `"Second-order SQL injection pattern"`.

## 4. Defensive Engineering Patterns

- Use bound parameters for every runtime literal without exception.
- Validate structural identifiers (`sort_by`, `order_dir`, table names) strictly against an explicit server-side dictionary allowlist (`{"price": "price_cents", "name": "title"}`).
- Run runtime database connections under least-privilege roles without administrative extensions or OS write privileges.

## 5. Further Reading & External References

- **SQLite Documentation — Query Planner & `sqlite_schema` / `sqlite_master`:** https://www.sqlite.org/schematab.html
- **PortSwigger Web Security Academy — SQL Injection (Union & Blind):** https://portswigger.net/web-security/sql-injection
- **OWASP SQL Injection Prevention Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
- **OWASP Query Parameterization Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/Query_Parameterization_Cheat_Sheet.html
