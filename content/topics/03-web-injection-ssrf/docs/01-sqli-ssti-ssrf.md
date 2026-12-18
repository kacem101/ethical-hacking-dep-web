---
title: Injection & SSRF Bridge to Cloud/Net
order: 1
read_time_minutes: 7
difficulty: intermediate
authors:
  - Ethical Hacking Dept
---

# Injection & SSRF

While SQL Injection (SQLi) and Server-Side Template Injection (SSTI) compromise data and execution directly, **Server-Side Request Forgery (SSRF)** turns a web app into a pivot proxy inside private VPCs and Kubernetes clusters.

## SSRF Defenses That Actually Work
- Never rely solely on URL regex blacklists (bypassable via DNS rebinding, redirects, octal/IPv6 notation).
- Resolve target DNS first, reject private/RFC 1918/link-local CIDRs on the resolved socket address, disable automatic HTTP redirects, and enforce an explicit allowlist of external hosts.
- Enforce Cloud IMDSv2 (session token `PUT` header) and strict Kubernetes `NetworkPolicy` egress controls.
