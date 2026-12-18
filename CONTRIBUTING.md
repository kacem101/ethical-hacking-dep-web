# Contributing to Ethical Hacking Range

Welcome! Every club member can contribute new topic documentation, cheatsheets, study labs, and verification scripts via Pull Request.

## 1. Repository Layout

- `content/topics/<NN-topic-slug>/topic.yaml` — Topic metadata, prerequisites, and skill tags.
- `content/topics/<NN-topic-slug>/docs/*.md` — Learning modules and cheatsheets with YAML frontmatter.
- `content/topics/<NN-topic-slug>/challenges/<slug>/` — Challenge manifest (`challenge.yaml`), app source, `solution/WRITEUP.md`, and `solution/verify.py`.

## 2. Scaffolding New Content

Use `ehctl` to generate compliant templates:

```bash
ehctl new topic 07-web-graphql-security --pillar web
ehctl new challenge 04-cloud-web-iam-imds-storage s3-presigned-leak --driver docker
```

## 3. Security & Allowlist Rules (Enforced in CI)

Challenge manifests use a strict **allowlist schema** (no raw `docker-compose.yml` passthrough):
- Containers must run **non-root** (`user: "1000:1000"`, `runAsNonRoot: true`), with `read_only_rootfs: true` (use `writable_tmpfs` for `/tmp` or app write dirs).
- **Forbidden primitives:** `privileged: true`, `cap_add`, `seccomp: unconfined`, `pid: host`, `ipc: host`, `network_mode: host`, `devices`, host bind mounts (`hostPath`), and K8s `hostPort` / `runAsUser: 0` / `allowPrivilegeEscalation: true`.
- **Flags:** Never hardcode `EH_FLAG` inside long-running app environment variables! Use `flag.mode: dynamic_file` (`/run/secrets/eh_flag`) or `datastore_init` targeting `flag_target_service` only.
- **Mock Cloud IMDS:** Always target `http://imds.internal` on `network_tier: internal` (never assign `169.254.169.254` as a Docker bridge subnet).
- **Verification Scripts (`solution/verify.py`):** Connect to `http://127.0.0.1:8080` with header `Host: <instance>.labs.localhost` so tests run cleanly on Windows, macOS, and Linux.

## 4. Validate Before Opening a PR

```bash
python scripts/validate_repo.py --strict
```
