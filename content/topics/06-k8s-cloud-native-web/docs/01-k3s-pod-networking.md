---
title: K3s Pod Networking & NetworkPolicies
order: 1
read_time_minutes: 8
difficulty: advanced
authors:
  - Ethical Hacking Dept
---

# Kubernetes & K3s Pod Security

Every Ethical Hacking K3s lab runs inside its own isolated namespace (`eh-inst-<shortId>`) protected by a baseline `ResourceQuota`, `LimitRange`, and default-deny cross-namespace `NetworkPolicy`.

## Key Defensive Principles
- Never run containers as root (`runAsNonRoot: true`, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`).
- Mount secrets **only** onto the specific microservice pods that require them.
- Restrict pod-to-pod traffic even *within* the same namespace using granular `NetworkPolicy` selectors (`podSelector` + explicit port rules).
