# DMZ Proxy Misrouting & Internal Pivot — Walkthrough

## Vulnerability Mechanics
- `proxy` sits across both the edge network and the `internal: true` backend subnet.
- `proxy` attempts to block `/internal` and `/../`, yet forwards `;` path-matrix segments verbatim.
- `internal-api` strips matrix parameters (`;`) before running `posixpath.normpath`, resolving `/public/..;/internal/secret` to `/internal/secret`.

## Exploitation
```bash
curl -H "Host: <instance>.labs.localhost" http://127.0.0.1:8080/public/..;/internal/secret
```

## Remediation
Normalize paths strictly before applying reverse-proxy ACLs, reject matrix parameters `;` or `..` segments at the edge, and enforce mutual auth on internal APIs.
