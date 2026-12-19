"""Pure TUI state models, layout breakpoints, countdown formatting, and filter logic."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

ViewId = Literal["overview", "catalog", "labs", "admin", "cluster"]
LayoutMode = Literal["wide", "medium", "narrow", "too_small"]
FeedbackLevel = Literal["idle", "running", "success", "warning", "error", "cancelled"]

MIN_COLS = 64
MIN_ROWS = 18

PILLAR_OPTIONS = ["all", "web", "cloud", "net"]
STATUS_OPTIONS = ["all", "unsolved", "running", "independent", "guided"]
WRITEUP_OPTIONS = ["all", "available", "revealed", "unavailable"]


@dataclass
class CatalogFilterState:
    query: str = ""
    pillar: str = "all"
    status: str = "all"
    writeup: str = "all"
    tag: str = "all"

    def clear(self) -> None:
        self.query = ""
        self.pillar = "all"
        self.status = "all"
        self.writeup = "all"
        self.tag = "all"

    @property
    def is_filtered(self) -> bool:
        return bool(
            self.query.strip()
            or self.pillar != "all"
            or self.status != "all"
            or self.writeup != "all"
            or self.tag != "all"
        )


@dataclass
class OperationFeedback:
    level: FeedbackLevel = "idle"
    message: str = "Ready. Press ? for keyboard help."
    timestamp: str = ""


@dataclass
class TuiState:
    active_view: ViewId = "overview"
    layout_mode: LayoutMode = "wide"
    use_ansi_theme: bool = False
    user: dict[str, Any] | None = None
    topics: list[dict[str, Any]] = field(default_factory=list)
    docs: list[dict[str, Any]] = field(default_factory=list)
    challenges: list[dict[str, Any]] = field(default_factory=list)
    available_tags: list[dict[str, Any]] = field(default_factory=list)
    my_instances: list[dict[str, Any]] = field(default_factory=list)
    active_labs_count: int = 0
    max_labs_per_user: int = 2
    admin_health: dict[str, Any] | None = None
    admin_instances: list[dict[str, Any]] = field(default_factory=list)
    k3s_pods: list[tuple[str, str, str, str]] = field(default_factory=list)
    filters: CatalogFilterState = field(default_factory=CatalogFilterState)
    selected_challenge_id: str | None = None
    selected_instance_id: str | None = None
    feedback: OperationFeedback = field(default_factory=OperationFeedback)
    activity_history: list[str] = field(default_factory=list)

    @property
    def is_admin(self) -> bool:
        return bool(self.user and str(self.user.get("role", "")).lower() == "admin")


def breakpoint_for_size(width: int, height: int) -> LayoutMode:
    if width < MIN_COLS or height < MIN_ROWS:
        return "too_small"
    if width < 85:
        return "narrow"
    if width < 115:
        return "medium"
    return "wide"


def cycle_option(options: list[str], current: str) -> str:
    if not options:
        return current
    try:
        idx = options.index(current)
        return options[(idx + 1) % len(options)]
    except ValueError:
        return options[0]


def format_ttl_remaining(expires_at_utc: str, now: datetime | None = None) -> tuple[str, bool, bool]:
    """Return (formatted MM:SS / HH:MM:SS, expiring_soon, expired)."""
    if not expires_at_utc:
        return ("--:--", False, False)
    try:
        parsed = datetime.fromisoformat(expires_at_utc.replace("Z", "+00:00"))
        ref = now or datetime.now(timezone.utc)
        remaining = max(0, int((parsed - ref).total_seconds()))
        hours, rem = divmod(remaining, 3600)
        mins, secs = divmod(rem, 60)
        formatted = f"{hours}:{mins:02d}:{secs:02d}" if hours else f"{mins:02d}:{secs:02d}"
        return (formatted, 0 < remaining <= 300, remaining == 0)
    except ValueError:
        return (expires_at_utc[:19], False, False)


def now_hms() -> str:
    return datetime.now().strftime("%H:%M:%S")


def filter_challenges_local(challenges: list[dict[str, Any]], filters: CatalogFilterState) -> list[dict[str, Any]]:
    """Deterministic local filter matching backend search semantics for instant responsiveness."""
    q = filters.query.strip().lower().lstrip("#")
    results: list[dict[str, Any]] = []
    for c in challenges:
        if filters.pillar != "all" and str(c.get("pillar", "")).lower() != filters.pillar:
            continue
        if filters.tag != "all":
            tags = [str(t).lower() for t in c.get("tags", [])]
            if filters.tag.lower() not in tags:
                continue
        if filters.status != "all":
            solved = bool(c.get("isSolved"))
            guided = bool(c.get("isGuidedSolve"))
            running = bool(c.get("activeInstance"))
            if filters.status == "unsolved" and solved:
                continue
            if filters.status == "running" and not running:
                continue
            if filters.status == "independent" and not (solved and not guided):
                continue
            if filters.status == "guided" and not (solved and guided):
                continue
        if filters.writeup != "all":
            has_wu = bool(c.get("hasWriteup", True))
            revealed = bool(c.get("writeupRevealed"))
            if filters.writeup == "available" and not has_wu:
                continue
            if filters.writeup == "revealed" and not revealed:
                continue
            if filters.writeup == "unavailable" and has_wu:
                continue
        if q:
            hay = " ".join(
                [
                    str(c.get("id", "")),
                    str(c.get("title", "")),
                    str(c.get("summary", "")),
                    str(c.get("topicId", "")),
                    str(c.get("topicTitle", "")),
                    str(c.get("pillar", "")),
                    " ".join(str(t) for t in c.get("tags", [])),
                ]
            ).lower()
            if not all(term.lstrip("#") in hay for term in q.split()):
                continue
        results.append(c)
    return results
