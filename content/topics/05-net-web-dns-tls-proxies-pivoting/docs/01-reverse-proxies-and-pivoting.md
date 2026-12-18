---
title: Reverse Proxy Path Canonicalization, DMZ Segmentation & Zero-Trust Pivoting
order: 1
read_time_minutes: 14
difficulty: intermediate
authors:
  - Ethical Hacking Dept
---

# Reverse Proxy Path Canonicalization & DMZ Segmentation

Production networks commonly isolate internal microservices inside private subnets (`DMZ Proxy -> Internal Service`) so public clients never obtain a direct route to backend hosts. When segmentation relies purely on URL inspection at the DMZ boundary, **parser differentials** quietly collapse the perimeter.

## 1. The Multi-Tier DMZ Architecture

```text
Internet / Public Client
         |
         v  Edge Route (exposed)
+-----------------------------------+
| DMZ Proxy (dual-homed: edge+int)  |  Inspects raw request path: startsWith("/admin")?
+-----------------------------------+
         |
         v  Private Subnet (internal: true — unreachable directly)
+-----------------------------------+
| Internal Microservice             |  Normalizes path parameters / dot segments -> routes!
+-----------------------------------+
```

## 2. How Path Normalization & Matrix Parameters Diverge

According to **RFC 3986 Section 3.3**, URI path segments may carry **matrix parameters** delimited by semicolons (`;`), e.g. `/v1/users;version=2/profile`. Different HTTP frameworks treat `;`, `..`, trailing slashes, and percent-encoding incompatibly:

| Layer | Input Path | Interpretation |
|---|---|---|
| Raw prefix filter / Nginx `location` | `/public/..;/admin` | Does **not** start with `/admin` and lacks literal `/../` -> **ALLOWED** |
| Java Spring (`MatrixVariables`) / Tomcat / Custom backend normalizer | `/public/..;/admin` | Strips `;` metadata first (`/public/../admin`), resolves dot segments -> routes to **`/admin`**! |

The exact same mismatch recurs with:
- `%2e%2e/` vs `/` (single vs double URL decoding between proxy and origin)
- Backslash `\` normalization (`/../` vs `/..\` on IIS / proxies)
- Unicode / whitespace stripping or trailing dot handling

## 3. Research & Observation Mindset

When confronting an edge proxy guarding private endpoints:
- Probe normal routes alongside edge variants (`/public`, `/public/`, `/public;test`, `/public/%2e`, `/public/..;`) and compare error pages (`403` proxy rejection vs `404`/`200` upstream response!). Those response differences immediately tell you **which hop rejected your request**.
- Search which backend stack sits upstream (`Tomcat`, `Jetty`, `Spring`, `Envoy`, `Express`, custom Python/Go normalizers).
- **Search keywords:** `"Orange Tsai Breaking Parser Logic"`, `"RFC 3986 path segment matrix parameters"`, `"Nginx Spring boot ..; path traversal"`, `"Reverse proxy normalization differential"`.

## 4. Defense-in-Depth Remediation

1. **Reject ambiguity at the perimeter:** Edge proxies should reject any uncanonicalized `..`, `%2e`, `;` matrix syntax, or backslash `\` segments outright—or canonicalize **once** before ACL checks and forward only the canonical string.
2. **Adopt Zero-Trust inside the private network:** Network isolation is one layer, never the whole lock. Enforce **mTLS client identity** or signed internal service tokens (`Authorization`) inside every internal microservice.

## 5. Further Reading & External References

- **RFC 3986 Section 3.3 & 5.2.4 — URI Path Segments & Dot-Segment Removal:** https://www.rfc-editor.org/rfc/rfc3986#section-5.2.4
- **Orange Tsai — "Breaking Parser Logic: Take Your Path Normalization Off and Pop 0days Out":** https://i.blackhat.com/us-18/Wed-August-8/us-18-Orange-Tsai-Breaking-Parser-Logic-Take-Your-Path-Normalization-Off-And-Pop-0days-Out-2.pdf
- **PortSwigger Web Security Academy — Access Control & URL Parsing:** https://portswigger.net/web-security/access-control
- **OWASP Reverse Proxy & Zero Trust Architecture Guidance:** https://owasp.org/www-project-web-security-testing-guide/
