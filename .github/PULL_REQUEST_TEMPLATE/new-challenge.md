## New Challenge Submission

- **Topic:** `content/topics/<NN-topic-slug>/`
- **Challenge Slug:**
- **Pillar:** `web` | `cloud` | `net`
- **Driver:** `docker` | `k3s`

### Checklist
- [ ] `challenge.yaml` uses the strict allowlist schema (no unapproved keys, no `privileged`, no host bind mounts, non-root `user: "1000:1000"`).
- [ ] Dynamic flag uses `dynamic_file` (`/run/secrets/eh_flag`) or `datastore_init` (no `EH_FLAG` env var in long-running containers).
- [ ] `solution/WRITEUP.md` explains concepts, exploitation steps, and remediation/mitigation.
- [ ] `solution/verify.py` passes against `http://127.0.0.1:8080` with `Host: <instance>.labs.localhost`.
- [ ] `python scripts/validate_repo.py --strict` passes locally.
