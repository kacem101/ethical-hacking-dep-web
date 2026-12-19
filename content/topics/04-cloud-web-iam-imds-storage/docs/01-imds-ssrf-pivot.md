---
title: Cloud Instance Metadata Services (IMDSv1 vs IMDSv2) & Temporary IAM Roles
order: 1
read_time_minutes: 14
difficulty: beginner
authors:
  - Ethical Hacking Dept
---

# Cloud Instance Metadata Services & Temporary IAM Roles

In cloud environments (AWS EC2, GCP Compute Engine, Azure VM), compute workloads avoid storing static long-lived API keys on disk. Instead, workloads attach an **IAM Role / Managed Identity** and request short-lived credentials over the virtual instance network.

## 1. How Cloud Metadata Services Work

On real cloud hosts, the instance metadata service runs on the non-routable link-local IP `169.254.169.254` (HTTP port `80`):

```text
[ Compute Workload (Web Container) ]
   |
   +--> HTTP GET http://imds.internal/...   (In this range, `http://imds.internal`
                                             simulates `169.254.169.254` cleanly
                                             inside an isolated `internal: true` net)
   v
[ Instance Metadata Service (IMDS) ]
   - Exposes instance identity, user-data startup scripts, and IAM role endpoints
   - Returns ephemeral AccessKeyId + SecretAccessKey + SessionToken
```

*(Range convention: Labs simulate link-local metadata at `http://imds.internal` on an isolated private bridge so host routing and multi-tenant Docker networks never collide on `169.254.0.0/16`.)*

## 2. Why IMDSv1 Breaks When Paired With SSRF

Under **IMDSv1** (simple stateless `GET` requests):
1. Any Server-Side Request Forgery (`GET /fetch?url=...`) inside a compute workload sends requests from the same host/container network namespace.
2. Because IMDS trusts source IP (`127.0.0.1`/VPC link-local) without session headers, an attacker uses SSRF to enumerate `/` -> `/latest/` -> `/latest/meta-data/` -> role names -> JSON STS session credentials.
3. With temporary role tokens (`Token` / `SessionToken`), callers authenticate directly to private internal object stores (`S3` / `Blob` / `MinIO`) or cloud APIs scoped to that compute node's role—bypassing the public web tier entirely!

## 3. How IMDSv2 Defends the Boundary

**IMDSv2** transforms metadata retrieval into a session-oriented state machine:
1. Client sends `PUT /latest/api/token` with header `X-aws-ec2-metadata-token-ttl-seconds: 21600`.
2. IMDS rejects `PUT` requests carrying `X-Forwarded-For` (blocking open reverse proxies) and sets IP **TTL / Hop Limit = 1** so packets cannot traverse NAT/router hops.
3. Subsequent `GET /latest/meta-data/...` calls require header `X-aws-ec2-metadata-token: <token>`, which simple `GET`-only SSRF primitives cannot attach.

## 4. Mindset & Remediation Checklist

- **Never assume private networks are trustworthy:** An internal metadata endpoint without IMDSv2 is one SSRF away from total IAM credential theft.
- **Apply least-privilege IAM policies:** Scope object storage roles strictly to exact prefixes (`s3:GetObject` on `public-assets/*`, never `*`), and disallow SSRF-reachable workloads from holding administrative role attachments.
- **Search keywords:** `"AWS IMDSv1 vs IMDSv2 hop limit"`, `"SSRF to cloud IAM STS credential theft"`, `"GCP Metadata-Flavor Google"`, `"Azure IMDS Metadata true header"`.

## 5. Further Reading & External References

- **AWS EC2 Documentation — Instance Metadata Service (IMDSv2):** https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-service.html
- **AWS IAM — Temporary Security Credentials (STS):** https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_temp.html
- **OWASP Cloud-Native Application Security — SSRF & Cloud Metadata:** https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- **Hacking The Cloud — AWS IMDS Exploitation & Hardening:** https://hackingthe.cloud/aws/exploitation/ec2-metadata-ssrf/
