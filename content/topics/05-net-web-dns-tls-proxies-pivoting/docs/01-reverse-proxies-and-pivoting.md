---
title: Reverse Proxy Path Confusion & Internal Pivots
order: 1
read_time_minutes: 7
difficulty: intermediate
authors:
  - Ethical Hacking Dept
---

# Reverse Proxies, Segmentation & Path Discrepancies

Web architectures commonly place a public DMZ reverse proxy in front of internal microservices that sit on an isolated private subnet (`internal: true` in Docker or segmented VLANs in production).

## Why Path-Based Filtering Fails Across Hops

When the DMZ proxy blocks `/internal/` using raw prefix matching (`path.startswith("/internal")`), yet forwards the un-normalized URI (`/../internal/secret` or `/public/..;/internal/secret`) to an upstream service that normalizes `..;` / `..`, the ACL breaks!

## Remediation
- Canonicalize/normalize paths **once** before authorization decisions—or reject any request containing `..`, `;`, or encoded `%2e%2e` segments at the edge proxy.
- Enforce mutual TLS (`mTLS`) or service tokens on internal microservices rather than relying solely on network placement.
