"""Automated tests for ehctl CLI and ehtui Textual TUI."""

from __future__ import annotations

import json
from typing import Any

import pytest
from typer.testing import CliRunner

from eh_tooling.cli import app
from eh_tooling.tui.app import EthicalHackingTui, HelpModal
from eh_tooling.tui.banner import COMPACT_BANNER, render_banner


class FakeRangeClient:
    def list_challenges(self, pillar: str | None = None) -> list[dict[str, Any]]:
        return [
            {
                "id": "ssrf-imds-loot",
                "title": "SSRF to Cloud Bucket Loot",
                "pillar": "cloud",
                "difficulty": "medium",
                "driver": "docker",
                "points": 250,
                "tags": ["ssrf", "imds", "s3"],
                "summary": "Pivot through mock-imds to private S3.",
            }
        ]

    def admin_health(self) -> dict[str, Any]:
        return {
            "databaseOk": True,
            "caddyOk": True,
            "k3sEnabled": True,
            "exposureMode": "Localhost",
            "activeInstances": 1,
            "maxTotalActiveLabs": 25,
            "tunnel": {"mode": "Localhost", "isRunning": False, "publicUrl": None, "targetUrl": "http://eh-caddy:8080"},
        }

    def admin_instances(self) -> list[dict[str, Any]]:
        return [
            {
                "id": "11111111-1111-1111-1111-111111111111",
                "shortId": "ab12cd34",
                "username": "chef",
                "challengeId": "ssrf-imds-loot",
                "driver": "docker",
                "accessUrl": "http://ab12cd34.labs.localhost:8080",
                "hostHeader": "ab12cd34.labs.localhost",
                "status": "running",
                "expiresAtUtc": "2026-12-17T22:00:00Z",
            }
        ]


def test_banner_respects_width_and_no_color(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NO_COLOR", "1")
    narrow = render_banner(width=80, mode="Localhost", active_labs=1, max_labs=25)
    assert COMPACT_BANNER in narrow
    assert "[bold" not in narrow

    wide = render_banner(width=120, mode="NamedTunnel", active_labs=5, max_labs=25)
    assert "NAMEDTUNNEL" in wide
    assert "[bold" not in wide


def test_cli_doctor_json_and_no_color(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NO_COLOR", "1")
    runner = CliRunner()
    res = runner.invoke(app, ["doctor", "--json", "--api-url", "http://127.0.0.1:59999", "--proxy-url", "http://127.0.0.1:59998"])
    payload = json.loads(res.stdout)
    assert "checks" in payload
    assert any(c["component"] == "docker" for c in payload["checks"])


def test_cli_validate_strict_json(monkeypatch: pytest.MonkeyPatch) -> None:
    from pathlib import Path

    repo_root = Path(__file__).resolve().parents[2]
    monkeypatch.setenv("EH_REPO_ROOT", str(repo_root))
    runner = CliRunner()
    res = runner.invoke(app, ["validate", "--strict", "--json"])
    assert res.exit_code == 0, res.stdout
    payload = json.loads(res.stdout)
    assert payload["ok"] is True
    assert payload["topics"] == 6
    assert payload["challenges"] == 5


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [(80, 24), (160, 48)])
async def test_tui_navigation_resize_and_help_modal(size: tuple[int, int]) -> None:
    tui = EthicalHackingTui(client=FakeRangeClient())  # type: ignore[arg-type]
    async with tui.run_test(size=size) as pilot:
        await pilot.pause(0.1)
        await pilot.press("2")
        await pilot.pause(0.05)
        assert tui.query_one("#tabs").active == "tab-challenges"

        await pilot.press("3")
        await pilot.pause(0.05)
        assert tui.query_one("#tabs").active == "tab-instances"

        await pilot.press("?")
        await pilot.pause(0.05)
        assert isinstance(tui.screen, HelpModal)

        await pilot.press("escape")
        await pilot.pause(0.05)
        assert not isinstance(tui.screen, HelpModal)

        await pilot.press("q")
