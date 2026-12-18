"""Ethical Hacking ASCII/ANSI tactical banner with responsive & NO_COLOR fallbacks."""

from __future__ import annotations

import os

FULL_BANNER = r"""
  _____ _____ _   _ ___ ____    _    _       _   _    _    ____ _  _____ _   _  ____
 | ____|_   _| | | |_ _/ ___|  / \  | |     | | | |  / \  / ___| |/ /_ _| \ | |/ ___|
 |  _|   | | | |_| || | |     / _ \ | |     | |_| | / _ \| |   | ' / | ||  \| | |  _
 | |___  | | |  _  || | |___ / ___ \| |___  |  _  |/ ___ \ |___| . \ | || |\  | |_| |
 |_____| |_| |_| |_|___\____/_/   \_\_____| |_| |_/_/   \_\____|_|\_\___|_| \_|\____|
""".strip("\n")

COMPACT_BANNER = "ETHICAL HACKING // WEB · CLOUD · NETWORK RANGE"


def no_color_enabled() -> bool:
    return bool(os.environ.get("NO_COLOR")) or os.environ.get("TERM", "").lower() == "dumb"


def render_banner(width: int = 120, mode: str = "Localhost", active_labs: int = 0, max_labs: int = 25) -> str:
    """Render banner scaled for terminal width and color capability."""
    use_plain = no_color_enabled()
    status_line = f"[MODE: {mode.upper()}]  [ACTIVE LABS: {active_labs}/{max_labs}]  [WEB · CLOUD · NET]"

    if width < 92:
        if use_plain:
            return f"{COMPACT_BANNER}\n{status_line}"
        return f"[bold #10B981]{COMPACT_BANNER}[/]\n[#94A3B8]{status_line}[/]"

    if use_plain:
        return f"{FULL_BANNER}\n  {status_line}"

    return (
        f"[bold #10B981]{FULL_BANNER}[/]\n"
        f"  [bold #E2E8F0]ETHICAL HACKING RANGE[/]  [#64748B]|[/]  [#94A3B8]{status_line}[/]"
    )
