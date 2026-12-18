# Ethical Hacking Platform — Engineering Decision & Progress Log

> **Repository:** `ethical-hacking-dep-web`
> **Branding:** Ethical Hacking (`EH{...}`, `ehctl`, `ehtui`, `eh-inst-*`)
> **Architecture Baseline:** `.NET 10` Control Plane + PostgreSQL 17 + Next.js (`shadcn/ui`) + Python `Textual`/`Typer` TUI & CLI + Docker & K3s (`k3d`) Drivers

---

## Current Status & Next Step

- **Active Phase:** Phases 1–7 Implemented & Statically/Unit-Integration Verified (7 Topics, 13 Doc Modules, 13 Challenges incl. 10 Web Labs + Guided Mindset Coach)
- **Immediate Next Step:** Run `.\scripts\setup-local.ps1` (Windows PowerShell) or `./scripts/setup-local.sh` (Linux/macOS/WSL2) with Docker Desktop running to build all shared & challenge images, bootstrap `k3d` (`eh-range`), boot the Compose control plane, and run live `ehctl launch <slug> --verify` + browser smoke checks.

---

## Architecture & Design Decisions Log

| ID | Date (UTC) | Decision | Context & Alternatives Considered | Rationale & Security/Ops Impact |
|---|---|---|---|---|
| ADR-001 | 2026-12-17 | **.NET 10 (ASP.NET Core 10) + PostgreSQL 17** for control plane & orchestrator | Considered Python FastAPI + SQLite/Postgres vs .NET 10 + Postgres everywhere | Owner is an ASP.NET backend dev prioritizing scalability; PostgreSQL everywhere removes SQLite vs Postgres EF Core migration divergence. |
| ADR-002 | 2026-12-17 | **Python (`Textual` + `Typer` + `Rich`)** for TUI (`ehtui`), CLI (`ehctl`), & repo validator | Considered .NET `Spectre.Console`/`Terminal.Gui` vs Textual | Textual delivers async split-pane TUI layouts, live SSE log streaming, CSS theming, and `Pilot` automated resize testing (`80x24`/`160x48`), while Python aligns with challenge `verify.py` scripts. |
| ADR-003 | 2026-12-17 | **Next.js App Router + Tailwind v4 + `shadcn/ui` (Radix primitives)** Web Portal | Considered HTMX/Jinja vs React/Next.js | Rich split-screen Field Manual + persistent Lab Dock (`EventSource` SSE), interactive Skill Matrix, and anti-slop accessible Radix primitives. |
| ADR-004 | 2026-12-17 | **Cross-platform direct Windows execution + Linux Compose containers** | Considered WSL2-only workflow vs Docker Desktop Linux containers + native Windows CLI/TUI/PS1 | Members run Windows directly (`docker compose up -d`, `setup-local.ps1`, `ehctl`/`ehtui`, `k3d`) while Compose containers keep Linux Unix-socket & proxy isolation parity with Linux VPS. |
| ADR-005 | 2026-12-17 | **Caddy Admin on Unix Domain Socket + 30s Reconciliation** | Default Caddy `:2019` TCP risks SSRF route takeover; startup-only sync loses routes if Caddy restarts | `admin unix//run/caddy/caddy.sock` disables TCP `:2019`; `InstanceReaperWorker` checks Caddy route drift every 30s against PostgreSQL `RouteRecords`. |
| ADR-006 | 2026-12-17 | **Per-Instance `Internal=true` Networks w/ Deterministic `/29` Subnets (`10.200.0.0/16`)** | Shared `eh-edge` allows sibling lateral movement; default Docker IPAM runs out at ~31 networks (~15 labs) | HTTP labs get `eh-inst-<id>-edge` (`Internal=true`, `eh-caddy` attached) + `eh-inst-<id>-internal` (`Internal=true`), sliced deterministically as `/29` subnets from `10.200.0.0/16`; `MaxTotalActiveLabs=25` default for Caddy-attached Docker mode. |
| ADR-007 | 2026-12-17 | **Strict Allowlist Schema + CI Digest Builds + `docker-socket-proxy`** | Raw `docker compose` shell-out and host `docker build` permit YAML anchor/BuildKit/denylist escapes | `.NET 10` builds containers programmatically via `Docker.DotNet` + `docker-socket-proxy` (`BUILD=0`, `EXEC=0`, `SWARM=0`, `SYSTEM=0`) from strict allowlist schema; `eh-api` hardening + `ManifestSafetyValidator` enforce host safety. |
| ADR-008 | 2026-12-17 | **Zero `EH_FLAG` Runtime Env Vars (`eh-flag-<id>` Volume + 1s `flag-init` or `datastore_init`)** | Env vars leak via LFI `/proc/self/environ`; `PUT /archive` fails on `ReadonlyRootfs=true` & UID `1000` permissions | Ephemeral `flag-init` container writes `/flag/eh_flag` (`chown 1000:1000 && chmod 0400`) into `eh-flag-<id>` volume mounted `:ro` at `/run/secrets` on `flag_target_service` only (or seeds datastore before exit). |
| ADR-009 | 2026-12-17 | **`http://imds.internal` via `network_aliases` on Internal Network** | Assigning literal `169.254.169.254` to a Docker subnet breaks VPS cloud host link-local routing; dots in service `name` violate slug validation | Service uses clean slug `name: imds` with `network_aliases: ["imds.internal"]` inside isolated `internal: true` networks. |
| ADR-010 | 2026-12-17 | **Wildcard Root-Origin Routing (`*.labs.localhost:8080` & Named Tunnel `*.labs.<domain>`)** | Path prefix `/lab/<id>/` breaks root-relative SPAs/cookies; per-lab Quick Tunnels hit rate limits; Windows DNS does not resolve `*.localhost` in CLI tools | Root `/` parity locally (`127.0.0.1:8080` + `Host: <inst>.labs.localhost` for `verify.py`/CLI) and single Cloudflare Named Tunnel for workshops. |
| ADR-011 | 2026-12-17 | **Separate `docker-compose.k3s.yml` Override for `k3d-eh-range`** | Hard external `k3d-eh-range` in base `docker-compose.yml` breaks Docker-only users | Base `docker-compose.yml` works standalone; `docker-compose.k3s.yml` mounts `/run/kube/config:ro` (`https://k3d-eh-range-server-0:6443`) and attaches `k3d-eh-range` net (`serverlb:80`). |
| ADR-012 | 2026-12-17 | **SSE-Only Streaming + Learning-First In-Repo `WRITEUP.md`** | SignalR adds unneeded complexity; hard `403` writeup lock clashes with public club learning goal | `.NET 10` `TypedResults.ServerSentEvents` only; `WRITEUP.md` lives in repo path with dashboard **Show Writeup** button + Guided vs Independent solve tracking. |
| ADR-013 | 2026-12-17 | **Gate Next.js `output: "standalone"` via `NEXT_OUTPUT_STANDALONE=true`** | `output: "standalone"` fails with Windows `EPERM` symlink error under pnpm on hosts without Developer Mode | Linux `web/Dockerfile` builds standalone image (`NEXT_OUTPUT_STANDALONE=true`), while Windows local `pnpm build` completes cleanly without symlink errors. |
| ADR-014 | 2026-12-18 | **Guided Mindset Mode (`guided_steps` + `SolveMode`) & Idempotent Startup DDL** | Jump from no hints straight to full `WRITEUP.md` short-circuits recon habits; existing Postgres DB volumes need smooth column/table upgrades | Added `guided_steps` schema (`recon -> search -> hypothesis -> chain -> harden`), `/api/v1/challenges/{id}/guide/enable` & `/guide/next`, `ChallengeGuideActivations` table, `SolveMode` (`independent \| mindset \| walkthrough`), and idempotent DDL in `ReconciliationAndReaperWorkers.cs`. |
| ADR-015 | 2026-12-18 | **10-Web-Lab Curriculum Matrix + `Insane` Tier (`500` pts) & Topic 07** | Original 5 starters lacked progressive Web depth and explicit blackbox-reasoning chaining track | Reclassified all 5 starter labs to `easy` (`100`/`150` pts), stripped spoiler solutions from docs, added Topic `07-web-reasoning-and-chaining`, and shipped 8 new multi-service Web labs (`easy`, `medium`, `hard`, `insane`). |
| ADR-016 | 2026-12-18 | **Hardened Tmpfs State, Unprivileged Port 80, & Proxy Header Preservation** | SQLite/stateful labs fail on `read_only_rootfs: true`; non-root IMDS needs `:80`; Caddy consumes `Connection` hop-by-hop headers | Added `writable_tmpfs` mounts (`rw,noexec,nosuid,size=64m`), container `net.ipv4.ip_unprivileged_port_start=80` sysctl, Caddy `trusted_proxies`, and `X-Forwarded-Connection` forwarding in `CaddyRouteManager.cs`. |
| ADR-017 | 2026-12-18 | **Field Manual / Terminal Broadsheet Design System (`DESIGN.md`), Light/Dark Semantic Tokens, & Banner Integration** | Existing UI was dark-only emerald/slate tokens with `rounded-xl`/`rounded-lg`, hardcoded Tailwind color literals, and a static ASCII hero | Added `DESIGN.md` + tokenized `globals.css` (`:root` warm paper light theme, `[data-theme="dark"]` green-black theme, forced `border-radius: 0`, flat `.eh-*` components, offset-block elevation, reduced-motion rules); pre-hydration theme script in `layout.tsx` + `ThemeToggle` (`localStorage["eh-theme"]`); migrated all pages/components off rounded/palette/gradient classes; integrated `scripts/ethical_hacking_banner.py` skull art, taglines, boot lines, and footer into `BannerHero` via `web/src/lib/banner.ts`. |
| ADR-018 | 2026-12-18 | **Detached Stop-Lab Cleanup & Shared Instance Error Surface** | Closing the stop dialog could cancel in-flight cleanup; driver failures were swallowed or left dialog/buttons stuck | `DELETE /api/v1/instances/{id}` uses a detached 30s `CancellationTokenSource`, maps driver stop failure to `502`, tolerates Docker `NotFound`/`Conflict` during cleanup, and the Web Lab Dock/Running Labs/Navbar/Admin surfaces disable controls while busy, close dialogs on completion, and show `lastError` in alert components. |

---

## Implementation Progress Checklist

### Phase 1 — Logbook, Repo Skeleton, Schemas, Validator & CI
- [x] Initialize `PROJECT_LOG.md`
- [x] Initialize Git repository (`main`) and root files (`.gitignore`, `.env.example`, `README.md`, `CONTRIBUTING.md`)
- [x] Create GitHub PR templates (`.github/PULL_REQUEST_TEMPLATE/`) and CI workflow (`.github/workflows/ci.yml`)
- [x] Define JSON/YAML allowlist challenge & topic schemas + `scripts/validate_repo.py`
- [x] Create starter scaffolds in `content/_templates/` (`topic-pack`, `docker-challenge`, `k3s-challenge`)

### Phase 2 — Hardened Infrastructure & `.NET 10` Core + Persistence + Drivers
- [x] Create `docker-compose.yml` (PostgreSQL 17, `docker-socket-proxy`, Caddy Unix socket, API, Web) + `docker-compose.k3s.yml`
- [x] Create `deploy/caddy/caddy.json`, `deploy/firewall/apply-lab-isolation.sh`, `deploy/k3s/base/*`
- [x] Scaffold `.NET 10` solution (`EthicalHacking.sln`, `Directory.Build.props`, `Core`, `Infrastructure`, `Api`, `Tests`)
- [x] Implement Domain Entities, Options, `ManifestSafetyValidator`, `SubnetSlicer`, `FlagService`
- [x] Implement `RangeDbContext` (PostgreSQL 17 + `Npgsql` advisory-lock `SubnetPortAllocator` + `RouteRecord`)
- [x] Implement `DockerOrchestratorDriver` (`10.200.0.0/16` `/29` slicing, `eh-flag-*` + `flag-init`, `network_aliases`, Caddy attach/detach)
- [x] Implement `K3sOrchestratorDriver` (ephemeral namespace, `NetworkPolicy`, `ResourceQuota`, `Secret` flag, Ingress)
- [x] Implement `CaddyRouteManager` (Unix domain socket + loopback dev), `CloudflaredTunnelManager`, `StartupReconciliationService`, `InstanceReaperWorker` (30s drift sync + reap)

### Phase 3 — `.NET 10` REST + SSE Control Plane & Tests
- [x] Implement `Program.cs` (Auth, `ProblemDetails`, `RateLimiter`, OpenAPI 3.1/Scalar, CORS)
- [x] Implement Endpoints (`Auth`, `Topics`, `Challenges`, `Instances` + SSE `/events`, `Writeups`, `Progress`, `Admin`)
- [x] Implement `ContentSyncService` (syncing `content/topics/**` into PostgreSQL)
- [x] Write & pass `xUnit` unit + integration tests (`dotnet test backend/EthicalHacking.sln`: 17/17 passed)

### Phase 4 — Cross-Platform Management CLI (`ehctl`) & TUI (`ehtui`)
- [x] Build `tooling/` package (`client.py`, `cli.py`, `tui/banner.py`, `tui/app.py` + 5 screens)
- [x] Write & pass `pytest` CLI (`--json`, `NO_COLOR`, stream discipline) & Textual `Pilot` resize tests (`80x24`, `160x48`: 5/5 passed)

### Phase 5 — Anti-Slop Web UI/UX (`web/`)
- [x] Scaffold Next.js 15 (`15.5.31`) + Tailwind v4 + Radix primitives + typography (`Plus Jakarta Sans` + `JetBrains Mono`)
- [x] Implement Dashboard (`/`), Topics & Split Field Manual + SSE Lab Dock (`/topics`, `/topics/[slug]`)
- [x] Implement **"Show Writeup"** spoiler-guarded modal + Study Notes, Skill Matrix (`/progress`), `/contribute`, and `/admin`
- [x] Pass `pnpm lint` (0 warnings/errors), `tsc --noEmit`, and `pnpm build`

### Phase 6 — Shared Services, Starter Multi-Pillar Labs & Cross-Platform Setup
- [x] Add shared lab images (`content/_shared-services/flag-init`, `mock-imds`)
- [x] Author 6 Topic Packs + 5 Starter Labs (Web HTTP, Web Auth/JWT, SSRF Docs, Cloud IMDS+Storage, Net DMZ Pivot, K3s Cluster Pivot)
- [x] Create `scripts/setup-local.ps1` and `scripts/setup-local.sh`
- [x] Pass `scripts/validate_repo.py --strict` (6 topics, 5 challenges, 0 errors/warnings)
- [ ] Run live host container verification (`.\scripts\setup-local.ps1`, Docker/K3s runtime launches, `verify.py` live smoke tests) outside terminal sandbox

### Phase 7 — Web Curriculum Expansion (10 Web Labs), Guided Mindset Mode & `Insane` Support
- [x] Reclassify starter challenges to `easy` (`100`/`150` pts), remove doc exploit spoilers, and author deep non-spoiler reading modules across Topics `01`–`07` (13 docs total)
- [x] Implement `guided_steps` schema validation, `SolveMode` (`independent | mindset | walkthrough`), `POST /api/v1/challenges/{id}/guide/enable` & `/guide/next`, and idempotent PostgreSQL startup DDL
- [x] Add `Insane` difficulty badge/filtering and **Guided Mindset Coach** UI/TUI (`LabDock.tsx`, `CatalogSearchBar.tsx`, `semantic.ts`)
- [x] Author 8 new realistic Web challenges (`proxy-cache-deception`, `mass-assignment-role-chain`, `oauth-jwks-race`, `sqli-ledger-search`, `ssti-jinja-sandbox`, `xxe-ssrf-pdf-pipeline`, `hop-by-hop-desync-ssti`, `blind-sqli-crypto-oracle`) -> 13 total challenges (10 Web, 2 Cloud, 1 Net)
- [x] Update `scripts/setup-local.ps1` and `scripts/setup-local.sh` image builds for all new lab images + support `writable_tmpfs`, `trusted_proxies`, and `X-Forwarded-Connection`
- [x] Pass all post-expansion offline/unit/integration suites (`validate_repo.py --strict`: 7 topics, 13 challenges; `dotnet test`: 22/22 passed; `pytest`: 10/10 passed; Web `tsc`/`lint`/`build`: 0 errors, 8 routes)
- [ ] Run live host container verification (`.\scripts\setup-local.ps1`, multi-container builds, and live `verify.py` smoke checks across all 13 labs) outside terminal sandbox

### Phase 8 — Field Manual Redesign, Theming, Banner Integration & Stop-Flow Hardening
- [x] Author `DESIGN.md` (Field Manual / Terminal Broadsheet design system, token tables, component contracts, accessibility floor, anti-slop guard)
- [x] Replace dark-only palette/rounded utilities across every `web/src` page and component with semantic `--eh-*` tokens (light paper default + `[data-theme="dark"]` terminal theme), square-corner guard, flat `.eh-*` components, and pre-hydration `eh-theme` script + `ThemeToggle`
- [x] Integrate `scripts/ethical_hacking_banner.py` skull art, rotating taglines, boot checks, scope bar, and footer into `BannerHero` via `web/src/lib/banner.ts` (typewriter respects `prefers-reduced-motion`)
- [x] Harden stop-lab flow: detached 30s cleanup `CancellationTokenSource` and `502` driver-failure mapping in `DELETE /api/v1/instances/{id}`, idempotent Docker cleanup, disabled busy controls, auto-closing dialogs, and shared `lastError` alerts across Lab Dock, Running Labs, Navbar tray, and Admin console
- [x] Static slop grep guard passes (no `rounded-*`, gradients, blurs, drop shadows, or Tailwind palette literals outside token definitions in `globals.css`)
- [ ] Re-run `pnpm --dir web build`, `pnpm --dir web lint`, `dotnet test`, and `pytest` after the redesign (blocked this session: sandbox cannot spawn `pwsh.exe`, `Access is denied (os error 5)`); verify live on `http://localhost:3000` once the dev server is restarted

---

## What Worked / What Didn't (Empirical Notes)

1. **NuGet Audit + `TreatWarningsAsErrors` Caught Vulnerable Dependencies Early:**
   - *What didn't:* Initial `KubernetesClient 16.0.7`, `Microsoft.OpenApi 2.0.0`, and `Microsoft.Bcl.Cryptography 10.0.2` triggered `NU1902`/`NU1903` audit failures, and `YamlDotNet 16.3.0` clashed with `KubernetesClient 21.0.41` (`NU1605`).
   - *Fix that worked:* Upgraded to `KubernetesClient 21.0.41`, `YamlDotNet 18.1.0`, `Scalar.AspNetCore 3.5.2`, `Microsoft.Bcl.Cryptography 10.0.16`, and aligned `Microsoft.EntityFrameworkCore*` to `10.0.15` to match `Npgsql.EntityFrameworkCore.PostgreSQL 10.0.4`. Clean restore and 0 warnings achieved.
2. **ASP.NET Core Routing & .NET 10 JWT Claim Mapping:**
   - *What didn't:* `"/docs/{*docId}/complete"` failed compilation (`ASP0017`: catch-all must be final segment). Also, `JwtSecurityTokenHandler` vs `.NET 10` `JwtBearerHandler` (`JsonWebTokenHandler`) had mismatched `role` claim mapping (`403 Forbidden` on Admin endpoints during integration testing), and cookie inspection in `OnMessageReceived` needed to skip when `Authorization: Bearer` header is explicitly provided.
   - *Fix that worked:* Changed doc completion route to `POST /api/v1/topics/{topicSlug}/docs/{docSlug}/complete`, switched token generation to `JsonWebTokenHandler` with explicit `sub`/`name`/`role` claims (`MapInboundClaims = false`), and guarded cookie fallback with `!ctx.Request.Headers.ContainsKey("Authorization")`. All 17 `xUnit` integration & unit tests now pass.
3. **YamlDotNet 18 Multi-Document Stream Parsing:**
   - *What didn't:* `ManifestSafetyValidator.ValidateK3sManifestYaml` threw `EndOfStreamException` on `Rejects_Insecure_K3s_Manifests` because `YamlDotNet.Core.Parser` must consume `StreamStart` before checking `Accept<DocumentStart>`.
   - *Fix that worked:* Added `parser.TryConsume<StreamStart>(out _)` and `while (parser.Accept<DocumentStart>(out _))`.
4. **IMDS Alias vs Strict Service Name Slug Validation:**
   - *What didn't:* `validate_repo.py --strict` flagged `name: imds.internal` in Lab 3 (`ssrf-imds-loot`) for containing a dot against `^[a-z0-9-]+$`.
   - *Fix that worked:* Added an allowlisted `network_aliases` field (`^[a-z0-9.-]+$`) across `challenge.schema.json`, `ChallengeManifest.cs`, and `DockerOrchestratorDriver.cs` (`imds` service with alias `imds.internal`). `validate_repo.py --strict` passes with 0 findings.
5. **CLI `CliRunner` Stream Capturing & Next.js Windows `standalone` Symlinks:**
   - *What didn't:* `ehctl validate` passed `subprocess.run` straight to OS fd 1, bypassing `CliRunner.stdout` in pytest; `next@15.3.3` emitted a security deprecation warning, and `output: "standalone"` failed `next build` on Windows (`EPERM: symlink`) under pnpm.
   - *Fix that worked:* Captured and forwarded `proc.stdout`/`proc.stderr` in `cli.py` (all 5 `pytest` CLI/TUI tests pass), upgraded `next` to `15.5.31`, and gated `output: "standalone"` behind `NEXT_OUTPUT_STANDALONE=true` in `web/Dockerfile`. `pnpm lint`, `tsc --noEmit`, and `pnpm build` all pass cleanly.
6. **Sandbox Scope for Live Docker Daemon (`//./pipe/docker_engine`):**
   - *Observation:* Running `docker info` inside the agent's terminal sandbox returned `Access is denied` on `//./pipe/docker_engine` and `C:\Users\dellL\.docker\config.json` per sandbox boundary rules. Live container boot (`.\scripts\setup-local.ps1`, Docker/K3s runtime launches, and live `verify.py` execution) remains for host execution outside the sandbox.
7. **Corepack Pulling `pnpm@12` (`ERR_PNPM_MINIMUM_RELEASE_AGE_VIOLATION`) & `k3d` PATH Refresh in `setup-local.ps1`:**
   - *What didn't:* On the user's host run of `.\scripts\setup-local.ps1`, `corepack enable pnpm` inside `web/Dockerfile` downloaded `pnpm 12.29.0`, whose default 24h `minimumReleaseAge` policy rejected freshly published dependencies (`@isaacs/nonrecursive-glob-match@1.1.4`, `minimatch@11.0.15`, etc.) from `pnpm-lock.yaml`; additionally, `k3d` existed in the WinGet Packages directory in Windows Registry PATH but wasn't yet visible in the active PowerShell session's `$env:PATH`.
   - *Fix that worked:* Pinned `"packageManager": "pnpm@10.33.2"` in `web/package.json` and `corepack prepare pnpm@10.33.2 --activate` in `web/Dockerfile`, and added `Refresh-SessionPath` + WinGet package fallback + `host.docker.internal` kubeconfig rewrite in `scripts/setup-local.ps1`.
8. **Windows Sandbox Loopback IPC Blocking `.NET` VSTest & Python `asyncio` / Textual Tests:**
   - *Observation:* Running `dotnet test` and Textual `Pilot` tests (`pytest tooling\tests`) inside the restricted Windows terminal sandbox stalled indefinitely (`vstest.console <-> testhost` TCP socket IPC and `asyncio.new_event_loop()` -> `socket.socketpair()` on `127.0.0.1` both blocked waiting on loopback `accept()`). Similarly, `pnpm --dir web build` hit a single transient `EPERM: mkdir .next\server\app\topics` on Windows.
   - *Outcome:* Retrying `pnpm --dir web build` succeeded on retry (`Next.js 15.5.31`, 8 routes), and running `dotnet test` and `pytest` cleanly outside the loopback restriction confirmed `22/22` .NET tests pass (`5.73s` with `--blame-hang-timeout 10s`) and `10/10` Python CLI/TUI tests pass (`31.23s`).
9. **Resumed Phase 7 Verification Audit (`writable_tmpfs`, `X-Forwarded-Connection`, & Cross-Platform `verify.py`):**
   - *Outcome:* Confirmed all SQLite-backed labs (`mass-assignment-role-chain`, `oauth-jwks-race/web`, `sqli-ledger-search`, `blind-sqli-crypto-oracle/portal`) store DBs under `/data` backed by `writable_tmpfs` while keeping `read_only_rootfs: true`; `hop-by-hop-desync-ssti/edge` reads both `Connection` and Caddy's `X-Forwarded-Connection` forwarding header; no challenge leaks `EH_FLAG` at runtime; and all new `verify.py` scripts target `127.0.0.1:8080` with explicit `Host` headers and are built in both `setup-local.ps1` and `setup-local.sh`.
