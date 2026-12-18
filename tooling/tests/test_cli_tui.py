"""Automated tests for ehctl CLI, theme/state modules, and ehtui Textual TUI."""

from __future__ import annotations

import json
from typing import Any

import pytest
from textual.widgets import Button, DataTable, Input
from typer.testing import CliRunner

from eh_tooling.cli import app
from eh_tooling.tui.app import EthicalHackingTui
from eh_tooling.tui.banner import COMPACT_BANNER, render_banner
from eh_tooling.tui.modals import (
    ConfirmModal,
    FlagSubmitModal,
    HelpModal,
    InspectorModal,
    LoginModal,
    MindsetGuideModal,
    WriteupModal,
)
from eh_tooling.tui.theme import PLUM_DARK, difficulty_label, solve_status_label, writeup_status_label


class FakeRangeClient:
    def __init__(self) -> None:
        self.token: str | None = "fake-admin-token"
        self.stopped_ids: list[str] = []
        self.launched_ids: list[str] = []
        self.submitted_flags: list[tuple[str, str]] = []
        self.guide_enabled: list[str] = []
        self.guide_unlocked_count: int = 0
        self._user = {"id": "u1", "username": "kacem", "email": "kacem@club.org", "role": "admin"}
        self._topics = [
            {
                "id": "02-web-auth-access-control",
                "title": "Authentication, JWT & Access Control",
                "order": 2,
                "pillar": "web",
                "summary": "JWT and BOLA flaws.",
                "skillTags": ["jwt", "bola"],
                "docsCount": 1,
                "docsCompleted": 1,
                "challengesCount": 1,
                "challengesSolved": 0,
                "challengesWithWriteupCount": 1,
                "activeInstancesCount": 1,
            },
            {
                "id": "04-cloud-web-iam-imds-storage",
                "title": "Cloud Web Attack Surface",
                "order": 4,
                "pillar": "cloud",
                "summary": "SSRF + IMDSv2.",
                "skillTags": ["ssrf", "imds", "s3"],
                "docsCount": 1,
                "docsCompleted": 0,
                "challengesCount": 1,
                "challengesSolved": 1,
                "challengesWithWriteupCount": 0,
                "activeInstancesCount": 0,
            },
        ]
        self._challenges = [
            {
                "id": "jwt-kid-bola",
                "topicId": "02-web-auth-access-control",
                "topicTitle": "Authentication, JWT & Access Control",
                "title": "JWT Kid Confusion & BOLA",
                "pillar": "web",
                "difficulty": "easy",
                "driver": "docker",
                "protocol": "http",
                "points": 150,
                "tags": ["jwt", "bola"],
                "summary": "Abuse unvalidated kid header key loading.",
                "isSolved": False,
                "isGuidedSolve": False,
                "writeupRevealed": False,
                "hasWriteup": True,
                "studyNotesCount": 2,
                "activeInstance": {
                    "id": "inst-user-1",
                    "shortId": "aa11bb22",
                    "challengeId": "jwt-kid-bola",
                    "driver": "docker",
                    "protocol": "http",
                    "accessUrl": "http://aa11bb22.labs.localhost:8080",
                    "hostHeader": "aa11bb22.labs.localhost",
                    "status": "running",
                    "expiresAtUtc": "2026-12-30T22:00:00Z",
                },
            },
            {
                "id": "ssrf-imds-loot",
                "topicId": "04-cloud-web-iam-imds-storage",
                "topicTitle": "Cloud Web Attack Surface",
                "title": "SSRF to Cloud Bucket Loot",
                "pillar": "cloud",
                "difficulty": "medium",
                "driver": "docker",
                "protocol": "http",
                "points": 250,
                "tags": ["ssrf", "imds", "s3"],
                "summary": "Pivot through mock-imds to private S3.",
                "isSolved": True,
                "isGuidedSolve": False,
                "writeupRevealed": False,
                "hasWriteup": False,
                "studyNotesCount": 0,
                "activeInstance": None,
            },
        ]
        self._my_instances = [
            {
                "id": "inst-user-1",
                "shortId": "aa11bb22",
                "challengeId": "jwt-kid-bola",
                "challengeTitle": "JWT Kid Confusion & BOLA",
                "topicId": "02-web-auth-access-control",
                "pillar": "web",
                "driver": "docker",
                "protocol": "http",
                "accessUrl": "http://aa11bb22.labs.localhost:8080",
                "hostHeader": "aa11bb22.labs.localhost",
                "status": "running",
                "expiresAtUtc": "2026-12-30T22:00:00Z",
            }
        ]

    def me(self) -> dict[str, Any]:
        return self._user

    def login(self, username_or_email: str, password: str) -> dict[str, Any]:
        self.token = "new-fake-token"
        self._user = {"id": "u1", "username": username_or_email, "email": f"{username_or_email}@club.org", "role": "admin"}
        return {"user": self._user, "token": self.token}

    def search_catalog(self, **_: Any) -> dict[str, Any]:
        return {
            "query": "",
            "topics": self._topics,
            "docs": [],
            "challenges": self._challenges,
            "availableTags": [
                {"tag": "jwt", "topicCount": 1, "challengeCount": 1, "solvedCount": 0},
                {"tag": "ssrf", "topicCount": 1, "challengeCount": 1, "solvedCount": 1},
            ],
        }

    def get_topic(self, slug: str) -> dict[str, Any]:
        return {
            "id": slug,
            "title": "Topic Detail",
            "docs": [{"id": f"{slug}/01", "slug": "01-intro", "title": "Intro Module", "completed": True}],
            "challenges": [],
        }

    def list_challenges(self, pillar: str | None = None) -> list[dict[str, Any]]:
        return self._challenges

    def list_my_instances(self) -> dict[str, Any]:
        return {
            "activeCount": len(self._my_instances),
            "maxActiveInstancesPerUser": 2,
            "instances": list(self._my_instances),
        }

    def admin_health(self) -> dict[str, Any]:
        return {
            "databaseOk": True,
            "caddyOk": True,
            "k3sEnabled": True,
            "exposureMode": "Localhost",
            "activeInstances": len(self._my_instances),
            "maxTotalActiveLabs": 25,
            "tunnel": {"mode": "Localhost", "isRunning": False, "publicUrl": None, "targetUrl": "http://eh-caddy:8080"},
        }

    def admin_instances(self) -> list[dict[str, Any]]:
        return [
            {
                "id": "inst-user-1",
                "shortId": "aa11bb22",
                "username": "kacem",
                "challengeId": "jwt-kid-bola",
                "driver": "docker",
                "accessUrl": "http://aa11bb22.labs.localhost:8080",
                "hostHeader": "aa11bb22.labs.localhost",
                "status": "running",
                "expiresAtUtc": "2026-12-30T22:00:00Z",
            }
        ]

    def submit_flag(self, challenge_id: str, flag: str) -> dict[str, Any]:
        self.submitted_flags.append((challenge_id, flag))
        return {"correct": True, "alreadySolved": False, "isGuided": False, "pointsAwarded": 150, "message": "Accepted!"}

    def launch_instance(self, challenge_id: str) -> dict[str, Any]:
        self.launched_ids.append(challenge_id)
        return self._my_instances[0]

    def extend_instance(self, instance_id: str) -> dict[str, Any]:
        return self._my_instances[0]

    def stop_instance(self, instance_id: str) -> None:
        self.stopped_ids.append(instance_id)
        self._my_instances = [i for i in self._my_instances if i["id"] != instance_id]

    def get_writeup(self, challenge_id: str, reveal: bool = False) -> dict[str, Any]:
        return {"challengeId": challenge_id, "title": "Writeup", "markdownBody": "# Steps\n1. Inspect token."}

    def reveal_writeup(self, challenge_id: str) -> dict[str, Any]:
        return {"challengeId": challenge_id, "title": "Writeup", "markdownBody": "# Steps\n1. Inspect token."}

    def _guide_payload(self, active: bool, unlocked: int) -> dict[str, Any]:
        steps = [
            {
                "id": "s1",
                "phase": "recon",
                "title": "Inspect JWT Header",
                "unlocked": unlocked >= 1,
                "prompt": "Decode the header returned by /token." if unlocked >= 1 else None,
                "searchKeywords": ["RFC 7515 kid parameter"] if unlocked >= 1 else [],
                "checkpointQuestion": "Where does the kid header point?" if unlocked >= 1 else None,
            },
            {
                "id": "s2",
                "phase": "hypothesis",
                "title": "Check Key Resolution",
                "unlocked": unlocked >= 2,
                "prompt": "Test how file paths resolve during signature verification." if unlocked >= 2 else None,
                "searchKeywords": ["JWT kid path traversal"] if unlocked >= 2 else [],
                "checkpointQuestion": "Which empty readable file always exists on Linux?" if unlocked >= 2 else None,
            },
        ]
        return {"mindsetModeActive": active, "unlockedCount": unlocked, "totalCount": 2, "steps": steps}

    def get_challenge(self, challenge_id: str) -> dict[str, Any]:
        base = next((c for c in self._challenges if c["id"] == challenge_id), self._challenges[0])
        return {**base, "mindsetGuide": self._guide_payload(bool(self.guide_enabled), self.guide_unlocked_count)}

    def enable_mindset_guide(self, challenge_id: str) -> dict[str, Any]:
        if challenge_id not in self.guide_enabled:
            self.guide_enabled.append(challenge_id)
        self.guide_unlocked_count = max(1, self.guide_unlocked_count)
        return self._guide_payload(True, self.guide_unlocked_count)

    def next_mindset_step(self, challenge_id: str) -> dict[str, Any]:
        self.guide_unlocked_count = min(2, max(1, self.guide_unlocked_count + 1))
        return self._guide_payload(True, self.guide_unlocked_count)


def test_banner_and_semantic_labels_respect_no_color(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NO_COLOR", "1")
    narrow = render_banner(width=80, mode="Localhost", active_labs=1, max_labs=25)
    assert COMPACT_BANNER in narrow
    assert "[bold" not in narrow

    wide = render_banner(width=120, mode="NamedTunnel", active_labs=5, max_labs=25)
    assert "NAMEDTUNNEL" in wide
    assert "[bold" not in wide

    solved = solve_status_label({"isSolved": True, "isGuidedSolve": False}, PLUM_DARK)
    guided = solve_status_label({"isSolved": True, "isGuidedSolve": True}, PLUM_DARK)
    running = solve_status_label({"activeInstance": {"shortId": "abc"}}, PLUM_DARK)
    wu_ready = writeup_status_label({"hasWriteup": True}, PLUM_DARK)
    assert solved == "✓ SOLVED"
    assert guided == "! GUIDED"
    assert running == "● RUNNING"
    assert wu_ready == "i READY"
    assert difficulty_label("insane", PLUM_DARK, plain=True) == "INSANE"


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
    assert payload["topics"] == 7
    assert payload["challenges"] == 13


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("size", "expected_mode", "expect_sidebar", "expect_inspector"),
    [
        ((160, 48), "wide", True, True),
        ((96, 30), "medium", False, True),
        ((80, 24), "narrow", False, False),
        ((50, 14), "too_small", False, False),
    ],
)
async def test_tui_responsive_breakpoints_and_minimum_size_guard(
    size: tuple[int, int],
    expected_mode: str,
    expect_sidebar: bool,
    expect_inspector: bool,
) -> None:
    tui = EthicalHackingTui(client=FakeRangeClient())  # type: ignore[arg-type]
    async with tui.run_test(size=size) as pilot:
        await pilot.pause(0.15)
        assert tui.state.layout_mode == expected_mode
        if expected_mode == "too_small":
            assert tui.query_one("#too-small-overlay").display is True
            assert tui.query_one("#workspace-body").display is False
        else:
            assert tui.query_one("#too-small-overlay").display is False
            assert tui.query_one("#workspace-body").display is True
            assert tui.query_one("#sidebar").display is expect_sidebar
            assert tui.query_one("#inspector-pane").display is expect_inspector
            activity = tui.query_one("#activity-bar")
            footer = tui.query_one("#footer-bar")
            assert activity.display is True
            assert activity.region.height == 1
            assert footer.display is True
            assert footer.region.height == 1
            assert activity.region.y + 1 == footer.region.y
            assert tui.state.feedback.level == "success"
        await pilot.press("q")


@pytest.mark.asyncio
async def test_tui_navigation_search_filters_and_input_isolation() -> None:
    client = FakeRangeClient()
    tui = EthicalHackingTui(client=client)  # type: ignore[arg-type]
    async with tui.run_test(size=(160, 48)) as pilot:
        await pilot.pause(0.15)

        await pilot.press("2")
        await pilot.pause(0.05)
        assert tui.state.active_view == "catalog"
        assert tui.query_one("#catalog-table", DataTable).row_count == 2

        # Typing inside search input must filter rows without firing app shortcuts (like s=sync, q=quit)
        await pilot.press("slash")
        await pilot.pause(0.05)
        assert isinstance(tui.focused, Input)
        await pilot.press("s", "s", "r", "f")
        await pilot.pause(0.05)
        assert tui.state.active_view == "catalog"
        assert tui.query_one("#catalog-table", DataTable).row_count == 1
        assert len(client.submitted_flags) == 0

        await pilot.press("escape")
        await pilot.pause(0.05)
        assert isinstance(tui.focused, DataTable)

        await pilot.press("c")
        await pilot.pause(0.05)
        assert tui.query_one("#catalog-table", DataTable).row_count == 2

        await pilot.press("t")
        await pilot.pause(0.05)
        assert tui.state.filters.tag == "jwt"
        assert tui.query_one("#catalog-table", DataTable).row_count == 1

        # Theme toggle F2 switches -ansi CSS class
        await pilot.press("f2")
        await pilot.pause(0.05)
        assert tui.state.use_ansi_theme is True
        assert tui.screen.has_class("-ansi")

        # Narrow inspector drawer test
        await pilot.press("i")
        await pilot.pause(0.05)
        assert isinstance(tui.screen, InspectorModal)
        await pilot.press("escape")
        await pilot.pause(0.05)
        assert not isinstance(tui.screen, InspectorModal)

        await pilot.press("?")
        await pilot.pause(0.05)
        assert isinstance(tui.screen, HelpModal)
        await pilot.press("escape")
        await pilot.pause(0.05)

        await pilot.press("q")


@pytest.mark.asyncio
async def test_tui_modals_login_flag_writeup_and_safe_confirm() -> None:
    client = FakeRangeClient()
    tui = EthicalHackingTui(client=client)  # type: ignore[arg-type]
    async with tui.run_test(size=(160, 48)) as pilot:
        await pilot.pause(0.15)
        await pilot.press("3")
        await pilot.pause(0.05)
        assert tui.state.active_view == "labs"
        assert tui.query_one("#my-labs-table", DataTable).row_count == 1

        # Destructive Stop modal defaults initial focus to Cancel (safe option)
        await pilot.press("x")
        await pilot.pause(0.05)
        assert isinstance(tui.screen, ConfirmModal)
        assert tui.screen.focused == tui.screen.query_one("#btn-cancel", Button)
        await pilot.press("escape")
        await pilot.pause(0.05)
        assert client.stopped_ids == []
        assert tui.state.feedback.level == "cancelled"

        # Confirming stop with 'y' deletes instance
        await pilot.press("x")
        await pilot.pause(0.05)
        await pilot.press("y")
        await pilot.pause(0.15)
        assert client.stopped_ids == ["inst-user-1"]
        assert tui.state.active_labs_count == 0

        # Login modal works interactively
        await pilot.press("a")
        await pilot.pause(0.05)
        assert isinstance(tui.screen, LoginModal)
        tui.screen.query_one("#login-user", Input).value = "alice"
        tui.screen.query_one("#login-pass", Input).value = "StrongPass123!"
        await pilot.press("enter")
        await pilot.pause(0.05)
        await pilot.press("enter")
        await pilot.pause(0.15)
        assert not isinstance(tui.screen, LoginModal)
        assert tui.state.user["username"] == "alice"

        # Submit flag modal & writeup modal work cleanly
        await pilot.press("2")
        await pilot.pause(0.05)
        await pilot.press("f")
        await pilot.pause(0.05)
        assert isinstance(tui.screen, FlagSubmitModal)
        tui.screen.query_one("#flag-input", Input).value = "EH{jwt_test_flag}"
        await pilot.press("enter")
        await pilot.pause(0.15)
        assert ("jwt-kid-bola", "EH{jwt_test_flag}") in client.submitted_flags

        await pilot.press("o")
        await pilot.pause(0.05)
        assert isinstance(tui.screen, WriteupModal)
        await pilot.press("escape")
        await pilot.pause(0.05)
        assert not isinstance(tui.screen, WriteupModal)

        await pilot.press("q")


@pytest.mark.asyncio
async def test_tui_mindset_guide_modal_enables_and_advances_steps() -> None:
    client = FakeRangeClient()
    tui = EthicalHackingTui(client=client)  # type: ignore[arg-type]
    async with tui.run_test(size=(160, 48)) as pilot:
        await pilot.pause(0.15)
        await pilot.press("2")
        await pilot.pause(0.05)
        await pilot.press("G")
        await pilot.pause(0.1)
        assert isinstance(tui.screen, MindsetGuideModal)
        await pilot.click("#btn-guide-enable")
        await pilot.pause(0.1)
        assert client.guide_enabled == ["jwt-kid-bola"]
        assert client.guide_unlocked_count == 1
        await pilot.click("#btn-guide-next")
        await pilot.pause(0.1)
        assert client.guide_unlocked_count == 2
        await pilot.press("escape")
        await pilot.pause(0.05)
        assert not isinstance(tui.screen, MindsetGuideModal)
        await pilot.press("q")
