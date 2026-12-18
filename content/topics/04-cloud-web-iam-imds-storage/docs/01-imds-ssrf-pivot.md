---
title: SSRF to Cloud Metadata & IAM Pivot
order: 1
read_time_minutes: 8
difficulty: intermediate
authors:
  - Ethical Hacking Dept
---

# SSRF to Cloud IMDS & Object Storage

In cloud-hosted web applications, an SSRF bug inside an image previewer or webhook tester becomes a cloud compromise when the instance metadata service (IMDS) exposes role credentials without a session token.

> **Range Convention:** All lab environments expose mock metadata at **`http://imds.internal`** on an isolated `internal: true` network instead of allocating `169.254.0.0/16` bridges, keeping VPS host networking safe.

## Attack Chain
1. Exploit SSRF on `/fetch?url=...` to query `http://imds.internal/latest/meta-data/iam/security-credentials/`.
2. Fetch the role JSON containing `Token` and `StorageEndpoint`.
3. Replay the token against the internal object store (`http://storage:9000/internal-artifacts/flag.txt?token=...`) to retrieve sensitive artifacts.

## Remediation
- Require IMDSv2 (`HttpPutResponseHopLimit = 1`, mandatory `PUT /latest/api/token`).
- Scope IAM role policies to specific prefixes rather than `s3:*` on `*`.
- Validate outbound SSRF destinations at the socket layer.
