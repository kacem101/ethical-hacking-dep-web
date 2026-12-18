---
title: Kubernetes & K3s Pod Networking, CoreDNS & NetworkPolicies
order: 1
read_time_minutes: 15
difficulty: intermediate
authors:
  - Ethical Hacking Dept
---

# Kubernetes & K3s Pod Networking, Service Discovery & NetworkPolicies

In Kubernetes (`K8s`/`K3s`), workloads shift from static IP addresses to ephemeral Pod IPs routed by virtual **ClusterIP Services**, **CoreDNS**, and declarative **`NetworkPolicy`** firewalls.

## 1. How Pod-to-Service Discovery Works in a Namespace

Every lab namespace (`eh-inst-<shortId>`) creates DNS entries automatically via CoreDNS:

```text
<Ingress> --> Service: web:8080 --> [ Web Pod (unprivileged UID 1000) ]
                                          |
                                          | DNS lookup: `<service-name>` or
                                          | `<svc>.<namespace>.svc.cluster.local`
                                          v
                                    Service: <internal-svc>:<port> --> [ Internal Pod + Secret ]
```

Key architectural invariants inside Kubernetes:
- **Flat intra-namespace networking by default:** Unless a `NetworkPolicy` restricts pod-to-pod traffic, **every Pod inside the same namespace can connect to every other Service/Pod IP** on any exposed container port.
- **Namespace isolation requires explicit `NetworkPolicy`:** Cross-namespace isolation does not happen purely from creating a separate namespace unless CNI (`flannel`/`calico`/`cilium` + `kube-router`) enforces ingress/egress `NetworkPolicy` rules.
- **ServiceAccount tokens & Secrets:** Never set `automountServiceAccountToken: true` on web pods unless needed, and mount `Secret` volumes **only** into the exact microservice pods that own them.

## 2. Kubernetes Restricted Pod Security Standards

Every pod running untrusted code or public HTTP traffic should conform to the **Kubernetes Restricted Pod Security Standard**:
- `runAsNonRoot: true`, `runAsUser >= 1000`
- `allowPrivilegeEscalation: false`
- `readOnlyRootFilesystem: true` (with `emptyDir` mounted strictly for `/tmp`)
- `capabilities.drop: ["ALL"]`
- Explicit `resources.limits` (`cpu`, `memory`) and `hostNetwork: false` / `hostPath` forbidden
- Secrets mounted read-only (`defaultMode: 0400`) inside `/run/secrets/` rather than injected into container `env:` variables (so SSRF/LFI into `/proc/self/environ` never leaks flags or API keys).

## 3. Research & Observation Mindset

When evaluating a containerized Kubernetes workload:
- Look for SSRF, template evaluation, or proxy endpoints that resolve internal hostnames. Ask: *"If this app runs inside a Kubernetes Pod, what DNS suffixes exist (`/etc/resolv.conf` search domains) and what sibling Services sit inside this namespace?"*
- Remember how `NetworkPolicy` behaves: `NetworkPolicy` rules are **additive** (`allow` rules); once *any* policy selects a Pod (`podSelector`), unlisted sources/ports are denied.
- **Search keywords:** `"Kubernetes DNS for Services and Pods"`, `"Kubernetes NetworkPolicy podSelector ingress"`, `"Kubernetes Pod Security Standards Restricted"`, `"automountServiceAccountToken security"`.

## 4. Further Reading & External References

- **Kubernetes Official Docs — DNS for Services and Pods:** https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/
- **Kubernetes Official Docs — Network Policies:** https://kubernetes.io/docs/concepts/services-networking/network-policies/
- **Kubernetes Official Docs — Pod Security Standards (`Restricted`):** https://kubernetes.io/docs/concepts/security/pod-security-standards/
- **OWASP Kubernetes Security Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html
