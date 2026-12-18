# Ethical Hacking — Web, Cloud & Network Range

```text
  _____ _   _     _           _   _   _            _    _
 | ____| |_| |__ (_) ___ __ _| | | | | | __ _  ___| | _(_)_ __   __ _
 |  _| | __| '_ \| |/ __/ _` | | | |_| |/ _` |/ __| |/ / | '_ \ / _` |
 | |___| |_| | | | | (_| (_| | | |  _  | (_| | (__|   <| | | | | (_| |
 |_____|\__|_| |_|_|\___\__,_|_| |_| |_|\__,_|\___|_|\_\_|_| |_|\__, |
                    WEB · CLOUD · NETWORK LEARNING RANGE        |___/
```

A self-hosted, learning-first **Web Application Security** platform (expanded to related **Cloud** and **Network** attack surfaces) with topic field manuals, isolated Docker & K3s lab orchestration, dynamic flag verification, skill tracking, and a terminal management console.

## Architecture Overview

- **Control Plane (`backend/`):** `.NET 10` (`ASP.NET Core 10` Minimal APIs, `EF Core 10` + PostgreSQL 17, `Docker.DotNet`, `KubernetesClient`, native SSE telemetry, `xUnit`).
- **Web Portal (`web/`):** `Next.js 15` (App Router, TypeScript, Tailwind CSS v4, `shadcn/ui`) featuring split Field Manuals + live Lab Dock, **Show Writeup** reveal with Guided vs. Independent solve tracking, Study Notes, and 3-pillar Skill Matrix.
- **CLI & TUI (`tooling/`):** Cross-platform Python `ehctl` CLI + `ehtui` (`Textual`) running natively in Windows PowerShell, macOS, and Linux.
- **Shared Content Repo (`content/`):** Topic packs (`topic.yaml`, `docs/*.md`), strict allowlist challenge specs (`challenge.yaml`), in-repo walkthroughs (`solution/WRITEUP.md`), and verification scripts (`solution/verify.py`).

## Quick Start (Windows, macOS & Linux)

1. Copy `.env.example` to `.env` (or let the setup script create it).
2. Run the cross-platform setup:
   - **Windows PowerShell:** `.\scripts\setup-local.ps1`
   - **Linux / macOS / WSL2:** `./scripts/setup-local.sh`
3. Open `http://localhost:3000` for the Web Portal, or run `ehctl tui` (`ehtui`) for terminal management.

See [CONTRIBUTING.md](CONTRIBUTING.md) to add a new topic, doc guide, or Docker/K3s challenge, and [PROJECT_LOG.md](PROJECT_LOG.md) for architecture decisions and progress tracking.
