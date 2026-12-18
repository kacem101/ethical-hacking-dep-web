"""Cross-platform Ethical Hacking management CLI (`ehctl`)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

import httpx
import typer
from rich.console import Console
from rich.table import Table

from eh_tooling.client import ApiError, RangeApiClient, default_api_url, default_proxy_url
from eh_tooling.tui.banner import no_color_enabled

app = typer.Typer(
    name="ehctl",
    help="Ethical Hacking Range CLI (Web · Cloud · Network). Respects NO_COLOR and --json.",
    no_args_is_help=True,
)
new_app = typer.Typer(help="Scaffold a new topic pack or hardened challenge.")
app.add_typer(new_app, name="new")


def _out_console() -> Console:
    return Console(no_color=no_color_enabled())


def _err_console() -> Console:
    return Console(stderr=True, no_color=no_color_enabled())


def _repo_root() -> Path:
    env_root = os.environ.get("EH_REPO_ROOT")
    if env_root:
        return Path(env_root).resolve()
    cwd = Path.cwd().resolve()
    for candidate in [cwd, *cwd.parents]:
        if (candidate / "scripts" / "validate_repo.py").is_file():
            return candidate
    return Path(__file__).resolve().parents[2]


@app.command()
def doctor(
    json_out: bool = typer.Option(False, "--json", help="Emit diagnostics as JSON to stdout."),
    api_url: str = typer.Option(default_api_url(), "--api-url", help="Control plane API URL."),
    proxy_url: str = typer.Option(default_proxy_url(), "--proxy-url", help="Caddy proxy URL."),
) -> None:
    """Check host prerequisites (Docker, k3d, kubectl, cloudflared, .NET API, Caddy)."""
    checks: list[dict[str, str | bool]] = []

    for tool, fix in [
        ("docker", "Install Docker Desktop (Windows/macOS) or Docker Engine (Linux)."),
        ("kubectl", "Install kubectl or enable Docker Desktop CLI tools."),
        ("k3d", "Run scripts/setup-local.ps1 (Windows) or scripts/setup-local.sh (Linux/macOS) to install k3d."),
        ("cloudflared", "Install cloudflared for Cloudflare Named Tunnel / Quick Tunnel fallback."),
        ("dotnet", "Install .NET 10 SDK (optional unless running backend natively)."),
    ]:
        found = shutil.which(tool) is not None
        checks.append({"component": tool, "ok": found, "detail": shutil.which(tool) or "not found", "next": "" if found else fix})

    api_ok = False
    api_detail = "unreachable"
    try:
        r = httpx.get(f"{api_url.rstrip('/')}/healthz", timeout=3.0)
        api_ok = r.status_code == 200
        api_detail = f"HTTP {r.status_code}"
    except Exception as exc:
        api_detail = str(exc)
    checks.append({"component": "eh-api", "ok": api_ok, "detail": api_detail, "next": "" if api_ok else "Run: docker compose up -d"})

    caddy_ok = False
    caddy_detail = "unreachable"
    try:
        r = httpx.get(f"{proxy_url.rstrip('/')}/healthz", timeout=3.0)
        caddy_ok = r.status_code == 200
        caddy_detail = f"HTTP {r.status_code}"
    except Exception as exc:
        caddy_detail = str(exc)
    checks.append({"component": "eh-caddy", "ok": caddy_ok, "detail": caddy_detail, "next": "" if caddy_ok else "Run: docker compose up -d"})

    if json_out:
        print(json.dumps({"ok": all(bool(c["ok"]) for c in checks[:1]), "checks": checks}, indent=2))
    else:
        table = Table(title="Ethical Hacking Range Doctor")
        table.add_column("Component")
        table.add_column("Status")
        table.add_column("Detail")
        table.add_column("Remediation")
        for c in checks:
            mark = "OK" if c["ok"] else "MISS"
            table.add_row(str(c["component"]), mark, str(c["detail"]), str(c["next"]))
        _out_console().print(table)

    if not checks[0]["ok"]:
        raise typer.Exit(code=1)


@app.command()
def validate(
    strict: bool = typer.Option(False, "--strict", help="Treat warnings as errors."),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON validation report to stdout."),
) -> None:
    """Validate content/topics YAML schemas, markdown frontmatter, and security policies."""
    root = _repo_root()
    script = root / "scripts" / "validate_repo.py"
    if not script.is_file():
        _err_console().print(f"Error: validator script not found at {script}. Set EH_REPO_ROOT or run inside repo.")
        raise typer.Exit(code=2)

    cmd = [sys.executable, str(script)]
    if strict:
        cmd.append("--strict")
    if json_out:
        cmd.append("--json")
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.stdout:
        sys.stdout.write(proc.stdout)
    if proc.stderr:
        sys.stderr.write(proc.stderr)
    raise typer.Exit(code=proc.returncode)


@app.command()
def sync(
    api_url: str = typer.Option(default_api_url(), "--api-url"),
    token: Optional[str] = typer.Option(None, "--token", envvar="EH_API_TOKEN"),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Trigger immediate repository content sync into PostgreSQL."""
    client = RangeApiClient(base_url=api_url, token=token)
    try:
        report = client.sync_content()
    except ApiError as exc:
        _err_console().print(f"Sync failed: {exc}")
        raise typer.Exit(code=1)

    if json_out:
        print(json.dumps(report, indent=2))
    else:
        _out_console().print(
            f"Synced {report['topicsSynced']} topics, {report['docsSynced']} docs, {report['challengesSynced']} challenges."
        )
        for w in report.get("warnings", []):
            _err_console().print(f"WARN: {w}")


@app.command()
def launch(
    challenge_id: str = typer.Argument(..., help="Challenge slug/ID to launch."),
    verify: bool = typer.Option(False, "--verify", help="Run challenge solution/verify.py using 127.0.0.1:8080 + Host header."),
    api_url: str = typer.Option(default_api_url(), "--api-url"),
    proxy_url: str = typer.Option(default_proxy_url(), "--proxy-url"),
    token: Optional[str] = typer.Option(None, "--token", envvar="EH_API_TOKEN"),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Launch an isolated lab instance and optionally execute its verify.py smoke test."""
    client = RangeApiClient(base_url=api_url, token=token)
    try:
        inst = client.launch_instance(challenge_id)
    except ApiError as exc:
        _err_console().print(f"Launch failed: {exc}")
        raise typer.Exit(code=1)

    if json_out:
        print(json.dumps(inst, indent=2))
    else:
        _out_console().print(f"Instance {inst['shortId']} running at {inst['accessUrl']} (Host: {inst['hostHeader']})")

    if verify:
        root = _repo_root()
        matches = list((root / "content" / "topics").glob(f"*/challenges/{challenge_id}/solution/verify.py"))
        if not matches:
            _err_console().print(f"Could not find solution/verify.py for '{challenge_id}'.")
            raise typer.Exit(code=2)
        env = os.environ.copy()
        env["EH_PROXY_URL"] = proxy_url
        env["EH_LAB_HOST"] = inst["hostHeader"]
        _err_console().print(f"Running {matches[0].name} against {proxy_url} with Host: {inst['hostHeader']} ...")
        proc = subprocess.run([sys.executable, str(matches[0])], env=env, check=False)
        if proc.returncode != 0:
            _err_console().print("Verification FAILED.")
            raise typer.Exit(code=proc.returncode)
        _err_console().print("Verification PASSED.")


@app.command()
def reap(
    dry_run: bool = typer.Option(False, "--dry-run", help="Inspect active instances without stopping expired ones."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Confirm destructive reap without prompting."),
    api_url: str = typer.Option(default_api_url(), "--api-url"),
    token: Optional[str] = typer.Option(None, "--token", envvar="EH_API_TOKEN"),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Reconcile Caddy routes and reap expired lab instances."""
    client = RangeApiClient(base_url=api_url, token=token)
    if dry_run:
        try:
            items = client.admin_instances()
        except ApiError as exc:
            _err_console().print(f"Dry-run query failed: {exc}")
            raise typer.Exit(code=1)
        if json_out:
            print(json.dumps({"dryRun": True, "activeInstances": items}, indent=2))
        else:
            _out_console().print(f"Dry-run: {len(items)} active instance(s) currently tracked.")
        return

    if not yes and sys.stdin.isatty():
        confirm = typer.confirm("Reconcile Caddy routes and reap expired lab instances now?")
        if not confirm:
            raise typer.Exit(code=0)

    try:
        res = client.admin_reap()
    except ApiError as exc:
        _err_console().print(f"Reap failed: {exc}")
        raise typer.Exit(code=1)
    if json_out:
        print(json.dumps(res, indent=2))
    else:
        _out_console().print(f"Reconciled and reaped expired instances at {res['timestampUtc']}.")


@app.command("build-local")
def build_local(
    challenge_id: Optional[str] = typer.Argument(None, help="Optional challenge ID (defaults to building shared + all local Docker challenges)."),
) -> None:
    """Dev-only helper: build shared helper and local challenge images on workstation Docker."""
    root = _repo_root()
    targets: list[tuple[str, Path]] = [
        ("eh-flag-init:local", root / "content" / "_shared-services" / "flag-init"),
        ("eh-mock-imds:local", root / "content" / "_shared-services" / "mock-imds"),
    ]

    for df in sorted((root / "content" / "topics").glob("*/challenges/*/Dockerfile")):
        chal_dir = df.parent
        if challenge_id and chal_dir.name != challenge_id:
            continue
        targets.append((f"eh-chal-{chal_dir.name}:local", chal_dir))

    for df in sorted((root / "content" / "topics").glob("*/challenges/*/*/Dockerfile")):
        svc_dir = df.parent
        chal_dir = svc_dir.parent
        if challenge_id and chal_dir.name != challenge_id:
            continue
        targets.append((f"eh-chal-{chal_dir.name}-{svc_dir.name}:local", svc_dir))

    for tag, build_dir in targets:
        if not (build_dir / "Dockerfile").is_file():
            continue
        _err_console().print(f"Building {tag} from {build_dir}...")
        proc = subprocess.run(["docker", "build", "-t", tag, str(build_dir)], check=False)
        if proc.returncode != 0:
            _err_console().print(f"Build failed for {tag}.")
            raise typer.Exit(code=proc.returncode)

    _out_console().print(f"Built {len(targets)} image(s) locally.")


@new_app.command("topic")
def new_topic(
    slug: str = typer.Argument(..., help="Topic folder slug e.g. 07-web-graphql"),
    title: str = typer.Option("New Security Topic", "--title"),
    pillar: str = typer.Option("web", "--pillar"),
) -> None:
    """Create a new topic pack from template."""
    root = _repo_root()
    tpl = root / "content" / "_templates" / "topic-pack"
    dest = root / "content" / "topics" / slug
    if dest.exists():
        _err_console().print(f"Topic already exists: {dest}")
        raise typer.Exit(code=1)
    shutil.copytree(tpl, dest)
    topic_yaml = dest / "topic.yaml"
    txt = topic_yaml.read_text(encoding="utf-8")
    txt = txt.replace("00-template-topic", slug).replace("Template Topic Title", title).replace("pillar: web", f"pillar: {pillar}")
    topic_yaml.write_text(txt, encoding="utf-8")
    _out_console().print(f"Created topic scaffold at {dest}")


@new_app.command("challenge")
def new_challenge(
    topic_slug: str = typer.Argument(..., help="Existing topic folder slug."),
    challenge_slug: str = typer.Argument(..., help="New challenge slug."),
    driver: str = typer.Option("docker", "--driver", help="docker or k3s"),
    pillar: str = typer.Option("web", "--pillar"),
) -> None:
    """Create a new challenge inside a topic from hardened allowlist templates."""
    root = _repo_root()
    tpl_name = "k3s-challenge" if driver == "k3s" else "docker-challenge"
    tpl = root / "content" / "_templates" / tpl_name
    dest = root / "content" / "topics" / topic_slug / "challenges" / challenge_slug
    if dest.exists():
        _err_console().print(f"Challenge already exists: {dest}")
        raise typer.Exit(code=1)
    shutil.copytree(tpl, dest)
    cy = dest / "challenge.yaml"
    txt = cy.read_text(encoding="utf-8")
    txt = (
        txt.replace("00-template-topic", topic_slug)
        .replace("template-docker-lab", challenge_slug)
        .replace("template-k3s-lab", challenge_slug)
        .replace("pillar: web", f"pillar: {pillar}")
        .replace("pillar: cloud", f"pillar: {pillar}")
    )
    cy.write_text(txt, encoding="utf-8")
    _out_console().print(f"Created {driver} challenge scaffold at {dest}")


@app.command()
def tui(
    api_url: str = typer.Option(default_api_url(), "--api-url"),
    token: Optional[str] = typer.Option(None, "--token", envvar="EH_API_TOKEN"),
) -> None:
    """Launch the interactive Ethical Hacking Management TUI (ehtui)."""
    from eh_tooling.tui.app import EthicalHackingTui

    EthicalHackingTui(api_url=api_url, token=token).run()
