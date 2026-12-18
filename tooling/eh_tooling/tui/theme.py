"""Semantic color tokens, ANSI/NO_COLOR fallbacks, and explicit symbol helpers for ehtui."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from rich.markup import escape

from eh_tooling.tui.banner import no_color_enabled


@dataclass(frozen=True)
class ThemePalette:
    name: str
    bg_canvas: str
    bg_panel: str
    bg_elevated: str
    border: str
    text_primary: str
    text_secondary: str
    text_muted: str
    selection: str
    success: str
    warning: str
    error: str
    info: str
    category: str


PLUM_DARK = ThemePalette(
    name="plum",
    bg_canvas="#17151D",
    bg_panel="#211E29",
    bg_elevated="#2C2734",
    border="#514957",
    text_primary="#F1EAF2",
    text_secondary="#B5AAB9",
    text_muted="#817887",
    selection="#A78BFA",
    success="#4ADE80",
    warning="#FBBF24",
    error="#FB7185",
    info="#38BDF8",
    category="#D8A4F0",
)

ANSI_SAFE = ThemePalette(
    name="ansi",
    bg_canvas="black",
    bg_panel="black",
    bg_elevated="bright_black",
    border="bright_black",
    text_primary="white",
    text_secondary="white",
    text_muted="bright_black",
    selection="magenta",
    success="green",
    warning="yellow",
    error="red",
    info="cyan",
    category="bright_magenta",
)


def active_palette(use_ansi: bool = False) -> ThemePalette:
    return ANSI_SAFE if use_ansi else PLUM_DARK


def paint(text: str, color: str | None = None, bold: bool = False, plain: bool | None = None) -> str:
    """Wrap text safely in Rich markup unless NO_COLOR/TERM=dumb is active."""
    use_plain = no_color_enabled() if plain is None else plain
    safe = escape(text)
    if use_plain or not color:
        return safe
    prefix = f"bold {color}" if bold else color
    return f"[{prefix}]{safe}[/]"


def status_token(
    symbol: str,
    label: str,
    role: str,
    palette: ThemePalette,
    bold: bool = True,
    plain: bool | None = None,
) -> str:
    """Always emit symbol + explicit text label alongside semantic color."""
    color_map = {
        "success": palette.success,
        "warning": palette.warning,
        "error": palette.error,
        "info": palette.info,
        "active": palette.info,
        "selection": palette.selection,
        "category": palette.category,
        "muted": palette.text_muted,
        "secondary": palette.text_secondary,
    }
    return paint(f"{symbol} {label}", color_map.get(role, palette.text_primary), bold=bold, plain=plain)


def solve_status_label(chal: dict[str, Any], palette: ThemePalette, plain: bool | None = None) -> str:
    if chal.get("activeInstance"):
        return status_token("●", "RUNNING", "selection", palette, plain=plain)
    if chal.get("isSolved"):
        if chal.get("isGuidedSolve"):
            return status_token("!", "GUIDED", "warning", palette, plain=plain)
        return status_token("✓", "SOLVED", "success", palette, plain=plain)
    return status_token("·", "TODO", "muted", palette, bold=False, plain=plain)


def writeup_status_label(chal: dict[str, Any], palette: ThemePalette, plain: bool | None = None) -> str:
    has_wu = chal.get("hasWriteup", True)
    notes = int(chal.get("studyNotesCount") or 0)
    if not has_wu:
        suffix = f" ({notes}n)" if notes > 0 else ""
        return status_token("-", f"NONE{suffix}", "muted", palette, bold=False, plain=plain)
    if chal.get("writeupRevealed") and not chal.get("isSolved"):
        return status_token("!", "REVEALED", "warning", palette, plain=plain)
    if chal.get("isSolved"):
        return status_token("✓", "UNLOCKED", "category", palette, plain=plain)
    return status_token("i", "READY", "category", palette, plain=plain)


def difficulty_label(difficulty: str, palette: ThemePalette, plain: bool | None = None) -> str:
    d = (difficulty or "easy").lower()
    if d == "insane":
        return paint("INSANE", palette.category, bold=True, plain=plain)
    if d == "hard":
        return paint("HARD", palette.error, bold=True, plain=plain)
    if d == "medium":
        return paint("MED", palette.warning, bold=True, plain=plain)
    return paint("EASY", palette.info, bold=False, plain=plain)


def driver_label(driver: str, palette: ThemePalette, plain: bool | None = None) -> str:
    drv = (driver or "docker").lower()
    color = palette.category if drv == "k3s" else palette.info
    return paint(drv.upper(), color, bold=False, plain=plain)


def truncate_text(value: str, max_len: int) -> str:
    if len(value) <= max_len:
        return value
    if max_len <= 1:
        return value[:max_len]
    return value[: max_len - 1] + "…"


def build_css(p: ThemePalette) -> str:
    """Generate cohesive TCSS layout & semantic surface styling."""
    return f"""
    Screen {{
        background: {p.bg_canvas};
        color: {p.text_primary};
    }}

    #header-bar {{
        dock: top;
        height: 3;
        background: {p.bg_panel};
        border-bottom: solid {p.border};
        padding: 0 1;
    }}

    #header-top, #header-sub {{
        height: 1;
    }}

    #nav-top {{
        dock: top;
        height: 2;
        background: {p.bg_panel};
        border-bottom: solid {p.border};
        padding: 0 1;
        display: none;
    }}

    #workspace-body {{
        height: 1fr;
    }}

    #sidebar {{
        width: 24;
        background: {p.bg_panel};
        border-right: solid {p.border};
        padding: 1 1;
    }}

    .sidebar-heading {{
        color: {p.text_muted};
        text-style: bold;
        margin: 0 0 1 0;
    }}

    .sidebar-health-heading {{
        color: {p.text_muted};
        text-style: bold;
        margin: 1 0 0 0;
    }}

    .nav-item {{
        height: 1;
        padding: 0 1;
        color: {p.text_secondary};
    }}

    .nav-item.-active {{
        background: {p.bg_elevated};
        color: {p.selection};
        text-style: bold;
    }}

    #main-column {{
        width: 1fr;
        height: 1fr;
        padding: 0 1;
    }}

    #inspector-pane {{
        width: 44;
        background: {p.bg_panel};
        border-left: solid {p.border};
        padding: 1 1;
        overflow-y: auto;
    }}

    #inspector-pane:focus-within {{
        border-left: tall {p.selection};
    }}

    #filter-bar {{
        height: auto;
        background: {p.bg_panel};
        border: solid {p.border};
        padding: 0 1;
        margin: 1 0 0 0;
    }}

    #filter-row {{
        height: 3;
        align-vertical: middle;
    }}

    #filter-input {{
        width: 1fr;
        background: {p.bg_canvas};
        color: {p.text_primary};
        border: solid {p.border};
    }}

    #filter-input:focus {{
        border: solid {p.selection};
        background: {p.bg_elevated};
    }}

    #filter-chips {{
        height: 1;
        color: {p.text_secondary};
        margin-bottom: 1;
    }}

    DataTable {{
        height: 1fr;
        background: {p.bg_canvas};
        color: {p.text_primary};
        border: solid {p.border};
        margin: 1 0;
    }}

    DataTable:focus {{
        border: tall {p.selection};
    }}

    DataTable > .datatable--header {{
        background: {p.bg_panel};
        color: {p.text_secondary};
        text-style: bold;
    }}

    DataTable > .datatable--cursor {{
        background: {p.bg_elevated};
        color: {p.selection};
        text-style: bold;
    }}

    DataTable > .datatable--hover {{
        background: {p.bg_panel};
    }}

    .panel-card {{
        background: {p.bg_panel};
        border: solid {p.border};
        padding: 1 2;
        margin: 1 0 0 0;
        height: auto;
    }}

    #overview-summary {{
        height: auto;
        margin: 1 0 0 0;
    }}

    .metric-card {{
        width: 1fr;
        height: 4;
        background: {p.bg_panel};
        border: solid {p.border};
        padding: 0 1;
        margin: 0 1 0 0;
    }}

    #log-drawer {{
        height: 9;
        background: {p.bg_panel};
        border: solid {p.border};
        padding: 0 1;
        margin: 0 0 1 0;
    }}

    #bottom-chrome {{
        dock: bottom;
        height: 2;
        background: {p.bg_panel};
    }}

    #activity-bar {{
        height: 1;
        background: {p.bg_elevated};
        color: {p.text_secondary};
        padding: 0 1;
    }}

    #footer-bar {{
        height: 1;
        background: {p.bg_panel};
        color: {p.text_muted};
        padding: 0 1;
    }}

    #too-small-overlay {{
        width: 1fr;
        height: 1fr;
        align: center middle;
        background: {p.bg_canvas};
        display: none;
    }}

    #too-small-box {{
        width: auto;
        max-width: 92%;
        height: auto;
        padding: 1 2;
        background: {p.bg_panel};
        border: solid {p.warning};
        color: {p.text_primary};
    }}

    ModalScreen {{
        align: center middle;
    }}

    .modal-surface {{
        width: 68;
        max-width: 92%;
        height: auto;
        max-height: 85%;
        padding: 1 2;
        background: {p.bg_elevated};
        border: tall {p.selection};
        color: {p.text_primary};
    }}

    .modal-surface-danger {{
        width: 64;
        max-width: 92%;
        height: auto;
        padding: 1 2;
        background: {p.bg_elevated};
        border: tall {p.error};
        color: {p.text_primary};
    }}

    .modal-surface-wide {{
        width: 94;
        max-width: 94%;
        height: 84%;
        padding: 1 2;
        background: {p.bg_panel};
        border: tall {p.selection};
        color: {p.text_primary};
    }}

    .modal-title {{
        text-style: bold;
        color: {p.text_primary};
        margin-bottom: 1;
    }}

    .modal-input {{
        background: {p.bg_canvas};
        color: {p.text_primary};
        border: solid {p.border};
        margin-bottom: 1;
    }}

    .modal-input:focus {{
        border: solid {p.selection};
    }}

    .modal-actions {{
        height: auto;
        margin-top: 1;
        align: right middle;
    }}

    Button {{
        margin-left: 1;
        background: {p.bg_panel};
        color: {p.text_primary};
        border: solid {p.border};
    }}

    Button:focus {{
        border: solid {p.selection};
        text-style: bold;
    }}

    Button.-primary {{
        background: {p.selection};
        color: {p.bg_canvas};
    }}

    Button.-danger {{
        background: {p.error};
        color: {p.bg_canvas};
    }}

    Screen.-ansi {{
        background: ansi_black;
        color: ansi_white;
    }}

    Screen.-ansi #header-bar,
    Screen.-ansi #nav-top {{
        background: ansi_black;
        border-bottom: solid ansi_bright_black;
    }}

    Screen.-ansi #sidebar {{
        background: ansi_black;
        border-right: solid ansi_bright_black;
    }}

    Screen.-ansi #inspector-pane {{
        background: ansi_black;
        border-left: solid ansi_bright_black;
    }}

    Screen.-ansi #inspector-pane:focus-within {{
        border-left: tall ansi_magenta;
    }}

    Screen.-ansi #filter-bar,
    Screen.-ansi .panel-card,
    Screen.-ansi .metric-card,
    Screen.-ansi #log-drawer,
    Screen.-ansi DataTable {{
        background: ansi_black;
        border: solid ansi_bright_black;
    }}

    Screen.-ansi #bottom-chrome,
    Screen.-ansi #footer-bar {{
        background: ansi_black;
    }}

    Screen.-ansi #activity-bar {{
        background: ansi_black;
        color: ansi_white;
    }}

    Screen.-ansi DataTable:focus,
    Screen.-ansi #filter-input:focus {{
        border: tall ansi_magenta;
    }}
    """
