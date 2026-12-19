#!/usr/bin/env python3
"""
Ethical Hacking — glitchy, colorful animated terminal banner (7-Mode Edition).
Pure Python 3.9+, no dependencies. Linux / macOS / Windows Terminal.

  python3 ethical_hacking_banner.py                         play 1 random mode
  python3 ethical_hacking_banner.py --mode breach,radar     pick from list (no immediate repeat)
  python3 ethical_hacking_banner.py --preset shell          shell|workshop|stand
  python3 ethical_hacking_banner.py --kiosk                 cycle modes, themes & text for projectors
  python3 ethical_hacking_banner.py --demo                  stay live: SPACE glitch, t theme, m opener, q quit
  python3 ethical_hacking_banner.py --quick                 ~1.5s classic, no flash/beep (shell startup)
  python3 ethical_hacking_banner.py --ascii                 ASCII-only fallback (auto on TERM=linux / NO_COLOR)
  python3 ethical_hacking_banner.py --record out.gif        record (.cast / .gif / .svg), anonymizes user@host

Environment overrides:
  EHB_MODE, EHB_THEME, EHB_PRESET, EHB_TEXT, EHB_SUBTITLE, EHB_CONFIG,
  EHB_NO_FLASH=1, EHB_NO_BEEP=1, EHB_ASCII=1, EHB_ONCE=1, NO_COLOR=1

Config file (default ~/.config/ehb/config.json or EHB_CONFIG):
  {"preset": "workshop", "theme": "synthwave", "mode": "breach,radar,scan", "once": true}
"""
import argparse
import colorsys
import getpass
import json
import math
import os
import random
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable

try:
    import select
    import termios
    import tty
except ImportError:  # Windows
    select = termios = tty = None
try:
    import msvcrt
except ImportError:
    msvcrt = None


# ───── embedded figlet glyphs (ansi_shadow = big, calvin_s = compact, ascii = fallback) ─────
FONT_BIG = {
    'A': (' █████╗ ', '██╔══██╗', '███████║', '██╔══██║', '██║  ██║', '╚═╝  ╚═╝'),
    'B': ('██████╗ ', '██╔══██╗', '██████╔╝', '██╔══██╗', '██████╔╝', '╚═════╝ '),
    'C': (' ██████╗', '██╔════╝', '██║     ', '██║     ', '╚██████╗', ' ╚═════╝'),
    'D': ('██████╗ ', '██╔══██╗', '██║  ██║', '██║  ██║', '██████╔╝', '╚═════╝ '),
    'E': ('███████╗', '██╔════╝', '█████╗  ', '██╔══╝  ', '███████╗', '╚══════╝'),
    'F': ('███████╗', '██╔════╝', '█████╗  ', '██╔══╝  ', '██║     ', '╚═╝     '),
    'G': (' ██████╗ ', '██╔════╝ ', '██║  ███╗', '██║   ██║', '╚██████╔╝', ' ╚═════╝ '),
    'H': ('██╗  ██╗', '██║  ██║', '███████║', '██╔══██║', '██║  ██║', '╚═╝  ╚═╝'),
    'I': ('██╗', '██║', '██║', '██║', '██║', '╚═╝'),
    'J': ('     ██╗', '     ██║', '     ██║', '██   ██║', '╚█████╔╝', ' ╚════╝ '),
    'K': ('██╗  ██╗', '██║ ██╔╝', '█████╔╝ ', '██╔═██╗ ', '██║  ██╗', '╚═╝  ╚═╝'),
    'L': ('██╗     ', '██║     ', '██║     ', '██║     ', '███████╗', '╚══════╝'),
    'M': ('███╗   ███╗', '████╗ ████║', '██╔████╔██║', '██║╚██╔╝██║', '██║ ╚═╝ ██║', '╚═╝     ╚═╝'),
    'N': ('███╗   ██╗', '████╗  ██║', '██╔██╗ ██║', '██║╚██╗██║', '██║ ╚████║', '╚═╝  ╚═══╝'),
    'O': (' ██████╗ ', '██╔═══██╗', '██║   ██║', '██║   ██║', '╚██████╔╝', ' ╚═════╝ '),
    'P': ('██████╗ ', '██╔══██╗', '██████╔╝', '██╔═══╝ ', '██║     ', '╚═╝     '),
    'Q': (' ██████╗ ', '██╔═══██╗', '██║   ██║', '██║▄▄ ██║', '╚██████╔╝', ' ╚══▀▀═╝ '),
    'R': ('██████╗ ', '██╔══██╗', '██████╔╝', '██╔══██╗', '██║  ██║', '╚═╝  ╚═╝'),
    'S': ('███████╗', '██╔════╝', '███████╗', '╚════██║', '███████║', '╚══════╝'),
    'T': ('████████╗', '╚══██╔══╝', '   ██║   ', '   ██║   ', '   ██║   ', '   ╚═╝   '),
    'U': ('██╗   ██╗', '██║   ██║', '██║   ██║', '██║   ██║', '╚██████╔╝', ' ╚═════╝ '),
    'V': ('██╗   ██╗', '██║   ██║', '██║   ██║', '╚██╗ ██╔╝', ' ╚████╔╝ ', '  ╚═══╝  '),
    'W': ('██╗    ██╗', '██║    ██║', '██║ █╗ ██║', '██║███╗██║', '╚███╔███╔╝', ' ╚══╝╚══╝ '),
    'X': ('██╗  ██╗', '╚██╗██╔╝', ' ╚███╔╝ ', ' ██╔██╗ ', '██╔╝ ██╗', '╚═╝  ╚═╝'),
    'Y': ('██╗   ██╗', '╚██╗ ██╔╝', ' ╚████╔╝ ', '  ╚██╔╝  ', '   ██║   ', '   ╚═╝   '),
    'Z': ('███████╗', '╚══███╔╝', '  ███╔╝ ', ' ███╔╝  ', '███████╗', '╚══════╝'),
    '0': (' ██████╗ ', '██╔═████╗', '██║██╔██║', '████╔╝██║', '╚██████╔╝', ' ╚═════╝ '),
    '1': (' ██╗', '███║', '╚██║', ' ██║', ' ██║', ' ╚═╝'),
    '2': ('██████╗ ', '╚════██╗', ' █████╔╝', '██╔═══╝ ', '███████╗', '╚══════╝'),
    '3': ('██████╗ ', '╚════██╗', ' █████╔╝', ' ╚═══██╗', '██████╔╝', '╚═════╝ '),
    '4': ('██╗  ██╗', '██║  ██║', '███████║', '╚════██║', '     ██║', '     ╚═╝'),
    '5': ('███████╗', '██╔════╝', '███████╗', '╚════██║', '███████║', '╚══════╝'),
    '6': (' ██████╗ ', '██╔════╝ ', '███████╗ ', '██╔═══██╗', '╚██████╔╝', ' ╚═════╝ '),
    '7': ('███████╗', '╚════██║', '    ██╔╝', '   ██╔╝ ', '   ██║  ', '   ╚═╝  '),
    '8': (' █████╗ ', '██╔══██╗', '╚█████╔╝', '██╔══██╗', '╚█████╔╝', ' ╚════╝ '),
    '9': (' █████╗ ', '██╔══██╗', '╚██████║', ' ╚═══██║', ' █████╔╝', ' ╚════╝ '),
    '-': ('      ', '      ', '█████╗', '╚════╝', '      ', '      '),
    '_': ('        ', '        ', '        ', '        ', '███████╗', '╚══════╝'),
    '.': ('   ', '   ', '   ', '   ', '██╗', '╚═╝'),
    ':': ('   ', '██╗', '╚═╝', '██╗', '╚═╝', '   '),
    '!': ('██╗', '██║', '██║', '╚═╝', '██╗', '╚═╝'),
    '?': ('██████╗ ', '╚════██╗', '  ▄███╔╝', '  ▀▀══╝ ', '  ██╗   ', '  ╚═╝   '),
    '/': ('    ██╗', '   ██╔╝', '  ██╔╝ ', ' ██╔╝  ', '██╔╝   ', '╚═╝    '),
    '#': (' ██╗ ██╗ ', '████████╗', '╚██╔═██╔╝', '████████╗', '╚██╔═██╔╝', ' ╚═╝ ╚═╝ '),
    '@': (' ██████╗ ', '██╔═══██╗', '██║██╗██║', '██║██║██║', '╚█║████╔╝', ' ╚╝╚═══╝ '),
    '&': ('   ██╗   ', '   ██║   ', '████████╗', '██╔═██╔═╝', '██████║  ', '╚═════╝  '),
    '<': ('  ██╗', ' ██╔╝', '██╔╝ ', '╚██╗ ', ' ╚██╗', '  ╚═╝'),
    '>': ('██╗  ', '╚██╗ ', ' ╚██╗', ' ██╔╝', '██╔╝ ', '╚═╝  '),
    '*': ('      ', '▄ ██╗▄', ' ████╗', '▀╚██╔▀', '  ╚═╝ ', '      '),
    '(': (' ██╗', '██╔╝', '██║ ', '██║ ', '╚██╗', ' ╚═╝'),
    ')': ('██╗ ', '╚██╗', ' ██║', ' ██║', '██╔╝', '╚═╝ '),
    '[': ('███╗', '██╔╝', '██║ ', '██║ ', '███╗', '╚══╝'),
    ']': ('███╗', '╚██║', ' ██║', ' ██║', '███║', '╚══╝'),
}
FONT_COMPACT = {
    'A': ('╔═╗', '╠═╣', '╩ ╩'),
    'B': ('╔╗ ', '╠╩╗', '╚═╝'),
    'C': ('╔═╗', '║  ', '╚═╝'),
    'D': ('╔╦╗', ' ║║', '═╩╝'),
    'E': ('╔═╗', '║╣ ', '╚═╝'),
    'F': ('╔═╗', '╠╣ ', '╚  '),
    'G': ('╔═╗', '║ ╦', '╚═╝'),
    'H': ('╦ ╦', '╠═╣', '╩ ╩'),
    'I': ('╦', '║', '╩'),
    'J': (' ╦', ' ║', '╚╝'),
    'K': ('╦╔═', '╠╩╗', '╩ ╩'),
    'L': ('╦  ', '║  ', '╩═╝'),
    'M': ('╔╦╗', '║║║', '╩ ╩'),
    'N': ('╔╗╔', '║║║', '╝╚╝'),
    'O': ('╔═╗', '║ ║', '╚═╝'),
    'P': ('╔═╗', '╠═╝', '╩  '),
    'Q': ('╔═╗ ', '║═╬╗', '╚═╝╚'),
    'R': ('╦═╗', '╠╦╝', '╩╚═'),
    'S': ('╔═╗', '╚═╗', '╚═╝'),
    'T': ('╔╦╗', ' ║ ', ' ╩ '),
    'U': ('╦ ╦', '║ ║', '╚═╝'),
    'V': ('╦  ╦', '╚╗╔╝', ' ╚╝ '),
    'W': ('╦ ╦', '║║║', '╚╩╝'),
    'X': ('═╗ ╦', '╔╩╦╝', '╩ ╚═'),
    'Y': ('╦ ╦', '╚╦╝', ' ╩ '),
    'Z': ('╔═╗', '╔═╝', '╚═╝'),
    '0': ('┌─┐', '│ │', '└─┘'),
    '1': (' ┐ ', ' │ ', ' ┴ '),
    '2': ('┌─┐', '┌─┘', '└─┘'),
    '3': ('┌─┐', ' ─┤', '└─┘'),
    '4': ('┬ ┬', '└─┤', '  ┴'),
    '5': ('┌─┐', '└─┐', '└─┘'),
    '6': ('┌─┐', '├─┐', '└─┘'),
    '7': ('┌─┐', '  │', '  ┴'),
    '8': ('┌─┐', '├─┤', '└─┘'),
    '9': ('┌─┐', '└─┤', '└─┘'),
    '-': ('   ', '───', '   '),
    '_': ('    ', '    ', '────'),
    '.': (' ', ' ', 'o'),
    '!': ('┬', '│', 'o'),
    '?': ('┌─┐', ' ┌┘', ' o '),
    '#': ('─┼─', '─┼─', '   '),
    '@': ('┌─┐', '│└┘', '└──'),
    '&': (' ┬ ', '┌┼─', '└┘ '),
    '*': ('\\│/', '─ ─', '/│\\'),
    '[': ('┌─', '│ ', '└─'),
    ']': ('─┐', ' │', '─┘'),
}
FONT_ASCII = {
    'A': (' /\\ ', '/--\\', '/  \\'),
    'B': ('|==\\', '|==<', '|==/'),
    'C': (' /--', '|   ', ' \\--'),
    'D': ('|==\\', '|  |', '|==/'),
    'E': ('|---', '|-- ', '|---'),
    'F': ('|---', '|-- ', '|   '),
    'G': (' /--', '| -|', ' \\--'),
    'H': ('|  |', '|--|', '|  |'),
    'I': ('---', ' | ', '---'),
    'J': ('  |', '  |', '\\-/'),
    'K': ('| /', '|< ', '| \\'),
    'L': ('|  ', '|  ', '|__'),
    'M': ('|\\/|', '|  |', '|  |'),
    'N': ('|\\ |', '| \\|', '|  |'),
    'O': ('/--\\', '|  |', '\\--/'),
    'P': ('|==\\', '|==/', '|   '),
    'Q': ('/--\\', '| \\|', '\\__\\'),
    'R': ('|==\\', '|==/', '|  \\'),
    'S': (' /--', ' \\-\\', '--/ '),
    'T': ('---', ' | ', ' | '),
    'U': ('|  |', '|  |', '\\--/'),
    'V': ('\\  /', ' \\/ ', '  v '),
    'W': ('|  |', '|/\\|', 'v  v'),
    'X': ('\\ /', ' X ', '/ \\'),
    'Y': ('\\ /', ' | ', ' | '),
    'Z': ('---/', '  / ', '/---'),
    '0': ('/--\\', '| /|', '\\--/'),
    '1': (' /|', '  |', ' _|_'),
    '2': ('--\\', '/--', '\\__'),
    '3': ('--\\', ' -<', '--/'),
    '4': ('| |', '|-|', '  |'),
    '5': ('|--', '--\\', '--/'),
    '6': ('/--', '|-\\', '\\-/'),
    '7': ('---', '  /', ' / '),
    '8': ('/-\\', '>-<', '\\-/'),
    '9': ('/-\\', '\\-|', '--/'),
    '-': ('   ', '---', '   '),
    '_': ('   ', '   ', '___'),
    '.': (' ', ' ', '.'),
    '!': ('|', '|', '.'),
    '?': ('--\\', ' ? ', ' . '),
}
FONTS = {"big": (FONT_BIG, 3), "compact": (FONT_COMPACT, 2), "ascii": (FONT_ASCII, 2)}

SKULL_ART = [
    "          ▄██████████████▄          ",
    "      ▄██████████████████████▄      ",
    "    ▄██████████████████████████▄    ",
    "   ██████████████████████████████   ",
    "  ████████████████████████████████  ",
    " ███████▀      ▀████▀      ▀███████ ",
    " ██████         ████         ██████ ",
    " ██████   ██    ████    ██   ██████ ",
    " ██████▄      ▄██████▄      ▄██████ ",
    "  █████████████▀    ▀█████████████  ",
    "   ▀██████████  ▄██▄  ██████████▀   ",
    "     ▀████████████████████████▀     ",
    "       ██████▀██▀██▀██▀██████       ",
    "        ▀████▄██▄██▄██▄████▀        ",
    "          ▀██████████████▀          ",
]

SKULL_ASCII = [
    "         .@@@@@@@@@@@@@@.         ",
    "      .@@@@@@@@@@@@@@@@@@@@.      ",
    "    .@@@@@@@@@@@@@@@@@@@@@@@@.    ",
    "   @@@@@@@@@@@@@@@@@@@@@@@@@@@@   ",
    "  @@@@@@@'      '@@@@'      '@@@  ",
    "  @@@@@@          @@          @@  ",
    "  @@@@@@    ##    @@    ##    @@  ",
    "  @@@@@@@.      .@@@@.      .@@@  ",
    "   '@@@@@@@@@@@@'    '@@@@@@@@'   ",
    "     '@@@@@@@@@  .##.  @@@@@'     ",
    "       '@@@@@@@@@@@@@@@@@@'       ",
    "         '@@@@@|@@|@@|@@@'        ",
    "          '@@@@|@@|@@|@@'         ",
    "            '@@@@@@@@@@'          ",
]

TAGLINES = [
    "Think like an attacker. Defend like a professional.",
    "Scope first, exploit second.",
    "Permission is what separates a pentest from a crime.",
    "Every finding is a fix waiting to be written.",
    "Recon is most of the job. Patience is the rest.",
    "If you can break it, you can help secure it.",
    "Document everything. Reproduce everything.",
    "The best exploit is the one you report responsibly.",
    "Know the rules of engagement before you touch the keyboard.",
    "Curiosity is the first tool in the kit.",
    "Hack the system, not the people it protects.",
    "Defense in depth: assume one layer will fail.",
    "Default credentials are a vulnerability, not a feature.",
    "Patch early. Log everything. Trust nothing.",
    "Least privilege is a habit, not a setting.",
    "Write the report you would want to receive.",
    "A good red team makes the blue team stronger.",
    "Validate input. Then validate it again.",
    "Break things on purpose, with a signed scope.",
    "Learn the protocol before you attack the implementation.",
    "Responsible disclosure keeps everyone safer.",
]
BOOT_DEFAULT = [
    "Loading recon modules",
    "Mounting exploit sandbox",
    "Verifying written authorization",
    "Enabling responsible disclosure",
]
FOOTER = "Hack ethically. Get permission. Stay legal."

KIOSK_TEXTS = [
    ("ETHICAL HACKING", "Authorized Security Research"),
    ("RED TEAM OPS", "Adversary Simulation"),
    ("WEB SECURITY", "OWASP Top 10 Lab"),
    ("BINARY EXPLOIT", "Reverse Engineering"),
    ("BLUE TEAM", "Detect. Respond. Harden."),
]

PRESETS = {
    "shell": {
        "quick": True,
        "mode": "classic",
        "no_flash": True,
        "no_beep": True,
        "no_panels": True,
        "no_lock": True,
        "once": True,
    },
    "workshop": {
        "mode": "breach,ransom,radar,scan,sqli,bios",
        "theme": "rainbow",
        "demo": True,
        "no_beep": True,
    },
    "stand": {
        "kiosk": True,
        "mode": "classic,breach,ransom,radar,scan,sqli,bios",
        "theme": "rainbow",
        "no_beep": True,
    },
}


# ───────────────────────── globals & width-aware helpers ─────────────────────────
PAD = 8                                   # glitch margin on each side of the banner
UI_W, LOCK_DX, LOCK_W = 62, 47, 11        # info column + padlock block width
SPEED, LEVELS, DT = 1.0, 48, 0.012
TRUECOLOR, LOWBW, VIRTUAL, FF = True, False, False, False
NO_COLOR, ASCII_MODE, NO_FLASH, NO_BEEP = False, False, False, False
VT = 0.0                                  # virtual clock (headless recording)
MODE = "intro"                            # intro | quick | live | kiosk
ACTIVE_SHOW = "classic"
LAST_SHOW = None
RESIZED = False
TYPED = ""
PEND = {"burst": False, "theme": False, "egg": False, "mode": False, "quit": False}
S = {"t": 0.0, "n": 0}
A = L = REC = SCREEN = KEYS = None
BOOT_LINES, TAG = list(BOOT_DEFAULT), TAGLINES[0]

ESC = "\033["
RESET, BOLD, DIM, REV = ESC + "0m", ESC + "1m", ESC + "2m", ESC + "7m"
HIDE, SHOW = ESC + "?25l", ESC + "?25h"
CLEAR = ESC + "2J" + ESC + "H"
BLANK = ("", "", " ")                     # cell = (intensity, color, char)

GLYPHS_UNI = "01#$%&@!?<>/\\|{}[]=+*;:"
BLOCKS_UNI = "░▒▓█▀▄▌▐"
KATA_UNI = "ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎ0123456789"
GLYPHS_ASC = "01#$%&@!?<>/\\|{}[]=+*;:"
BLOCKS_ASC = "#*+=-:.:"
KATA_ASC = "0123456789ABCDEFabcdef"
FRAMES_UNI = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
FRAMES_ASC = "|/-\\"

GLYPHS = GLYPHS_UNI
BLOCKS = BLOCKS_UNI
KATA = KATA_UNI
FRAMES = FRAMES_UNI

NEON_HUES = [0.92, 0.5, 0.14, 0.33, 0.78, 0.07]
NEON_RGB = [(255, 0, 110), (0, 245, 255), (255, 230, 0), (57, 255, 20), (190, 60, 255), (255, 120, 0)]


def configure_glyph_mode(ascii_only: bool) -> None:
    """Switch glyph tables between Unicode box/block art and pure ASCII."""
    global ASCII_MODE, GLYPHS, BLOCKS, KATA, FRAMES
    ASCII_MODE = ascii_only
    if ascii_only:
        GLYPHS, BLOCKS, KATA, FRAMES = GLYPHS_ASC, BLOCKS_ASC, KATA_ASC, FRAMES_ASC
    else:
        GLYPHS, BLOCKS, KATA, FRAMES = GLYPHS_UNI, BLOCKS_UNI, KATA_UNI, FRAMES_UNI


def char_width(ch: str) -> int:
    """Return terminal display width of a single Unicode character."""
    if not ch:
        return 0
    if ord(ch) < 32 or ord(ch) == 127:
        return 0
    cat = unicodedata.category(ch)
    if cat in ("Mn", "Me", "Cf"):
        return 0
    eaw = unicodedata.east_asian_width(ch)
    return 2 if eaw in ("W", "F") else 1


def display_width(text: str) -> int:
    """Width-aware string length for centering without wide-glyph drift."""
    return sum(char_width(ch) for ch in text)


def truncate_width(text: str, max_w: int) -> str:
    """Truncate text so its terminal display width never exceeds max_w."""
    if max_w <= 0:
        return ""
    out_chars, w = [], 0
    for ch in text:
        cw = char_width(ch)
        if w + cw > max_w:
            break
        out_chars.append(ch)
        w += cw
    return "".join(out_chars)


def center_col(text: str, total_w: int) -> int:
    """1-indexed starting column to center `text` within `total_w` columns."""
    dw = display_width(text)
    return max(1, (total_w - dw) // 2 + 1)


def get_user_host() -> tuple[str, str]:
    """Return (user, host), automatically anonymized when recording."""
    if REC is not None or (A is not None and getattr(A, "record", None)):
        return "operator", "lab"
    try:
        user = getpass.getuser()
    except Exception:
        user = "operator"
    try:
        host = socket.gethostname()
    except Exception:
        host = "lab"
    return user, host


# ───────────────────────── flash-rate guard (max 3 flashes / sec) ─────────────────────────
class FlashGuard:
    """Enforces <= 3 flashes per rolling 1.0s window (WCAG photosensitivity cap)."""
    def __init__(self, max_per_sec: int = 3):
        self.max_per_sec = max_per_sec
        self.timestamps: list[float] = []

    def reset(self) -> None:
        self.timestamps.clear()

    def allow(self, t: float | None = None) -> bool:
        if NO_FLASH:
            return False
        ts = now() if t is None else t
        cutoff = ts - 1.0
        self.timestamps = [x for x in self.timestamps if x > cutoff]
        if len(self.timestamps) >= self.max_per_sec:
            return False
        self.timestamps.append(ts)
        return True


FLASH_GUARD = FlashGuard(max_per_sec=3)


# ───────────────────────── time / output ─────────────────────────
def now() -> float:
    return VT if VIRTUAL else time.time()


def sleep(t: float) -> None:
    global VT
    poll_keys()
    if FF or RESIZED:
        return
    if VIRTUAL:
        VT += t / SPEED
    else:
        time.sleep(t / SPEED)


def out(s: str) -> None:
    if REC:
        REC.write(s)
    if not VIRTUAL:
        sys.stdout.write(s)
        sys.stdout.flush()


def beep() -> None:
    if not NO_BEEP and not VIRTUAL and not FF:
        sys.stdout.write("\a")
        sys.stdout.flush()


def goto(row: int, col: int) -> str:
    return f"{ESC}{row};{col}H"


# ───────────────────────── color / themes ─────────────────────────
@lru_cache(maxsize=None)
def sgr(r: int, g: int, b: int) -> str:
    if NO_COLOR:
        return ""
    if TRUECOLOR:
        return f"{ESC}38;2;{r};{g};{b}m"
    q = lambda x: round(x / 255 * 5)
    return f"{ESC}38;5;{16 + 36 * q(r) + 6 * q(g) + q(b)}m"


@lru_cache(maxsize=None)
def bg_sgr(r: int, g: int, b: int) -> str:
    if NO_COLOR:
        return ""
    if TRUECOLOR:
        return f"{ESC}48;2;{r};{g};{b}m"
    q = lambda x: round(x / 255 * 5)
    return f"{ESC}48;5;{16 + 36 * q(r) + 6 * q(g) + q(b)}m"


class Theme:
    """Palette with semantic roles (danger/ok/warn/info/muted) so every mode follows --theme."""
    def __init__(self, stops, ghosts, glyphs, accents, roles=None):
        self.stops = stops
        self.ghosts = ghosts
        self.glyphs = glyphs
        self.accents = accents
        self.roles = roles or {
            "danger": (255, 45, 75),
            "ok": (57, 255, 20),
            "warn": (255, 205, 0),
            "info": (0, 225, 255),
            "muted": (120, 128, 145),
            "fg": (245, 245, 255),
        }
        self.cache = {}

    def _rgb(self, k: int, v: float) -> tuple[int, int, int]:
        if self.stops is None:
            r, g, b = (c * 255 for c in colorsys.hsv_to_rgb(k / LEVELS, 1, 1))
        else:
            n = len(self.stops)
            p = k / LEVELS * n
            i, f = int(p), p - int(p)
            a, b2 = self.stops[i % n], self.stops[(i + 1) % n]
            r, g, b = (a[j] + (b2[j] - a[j]) * f for j in range(3))
        return int(r * v), int(g * v), int(b * v)

    def sgr(self, x: float, v: float = 1.0) -> str:
        if NO_COLOR:
            return ""
        k = math.floor(x * LEVELS) % LEVELS
        key = (k, round(v * 8))
        s = self.cache.get(key)
        if s is None:
            s = self.cache[key] = sgr(*self._rgb(k, key[1] / 8))
        return s

    def accent(self, i: int) -> str:
        return sgr(*self.accents[i % len(self.accents)])

    def ghost(self) -> tuple[str, str]:
        return sgr(*self.ghosts[0]), sgr(*self.ghosts[1])

    def role_rgb(self, name: str) -> tuple[int, int, int]:
        return self.roles.get(name, self.roles["info"])

    def role(self, name: str) -> str:
        return sgr(*self.role_rgb(name))


THEMES = {
    "rainbow": Theme(
        None, ((255, 30, 70), (0, 240, 255)), KATA_UNI, NEON_RGB,
        roles={
            "danger": (255, 35, 95),
            "ok": (57, 255, 110),
            "warn": (255, 225, 0),
            "info": (0, 235, 255),
            "muted": (130, 138, 158),
            "fg": (255, 255, 255),
        },
    ),
    "matrix": Theme(
        [(0, 70, 0), (0, 210, 50), (150, 255, 160), (0, 210, 50)],
        ((0, 100, 30), (200, 255, 210)), KATA_UNI,
        [(0, 255, 70), (120, 255, 150), (0, 180, 40), (200, 255, 200)],
        roles={
            "danger": (180, 255, 80),
            "ok": (0, 255, 75),
            "warn": (120, 220, 60),
            "info": (80, 255, 175),
            "muted": (60, 120, 75),
            "fg": (220, 255, 225),
        },
    ),
    "synthwave": Theme(
        [(255, 0, 170), (150, 40, 255), (0, 220, 255), (150, 40, 255)],
        ((255, 0, 170), (0, 220, 255)), "▀▄█▌▐░▒▓",
        [(255, 0, 170), (0, 220, 255), (150, 40, 255), (255, 230, 90)],
        roles={
            "danger": (255, 0, 150),
            "ok": (0, 245, 212),
            "warn": (255, 215, 70),
            "info": (150, 90, 255),
            "muted": (135, 115, 168),
            "fg": (255, 240, 255),
        },
    ),
    "fire": Theme(
        [(140, 0, 0), (255, 50, 0), (255, 160, 0), (255, 235, 70), (255, 160, 0), (255, 50, 0)],
        ((255, 40, 0), (255, 225, 0)), "^*~'`.:,;",
        [(255, 60, 0), (255, 150, 0), (255, 220, 60), (255, 255, 200)],
        roles={
            "danger": (255, 40, 0),
            "ok": (255, 230, 75),
            "warn": (255, 150, 0),
            "info": (255, 195, 110),
            "muted": (145, 100, 85),
            "fg": (255, 248, 230),
        },
    ),
    "ice": Theme(
        [(255, 255, 255), (150, 230, 255), (30, 150, 255), (150, 230, 255)],
        ((30, 120, 255), (210, 255, 255)), "*+.:·∙°",
        [(180, 240, 255), (60, 170, 255), (255, 255, 255), (120, 200, 255)],
        roles={
            "danger": (255, 130, 180),
            "ok": (140, 245, 255),
            "warn": (210, 235, 255),
            "info": (60, 175, 255),
            "muted": (110, 145, 175),
            "fg": (245, 252, 255),
        },
    ),
    "mono": Theme(
        [(100, 100, 100), (255, 255, 255), (100, 100, 100)],
        ((90, 90, 90), (230, 230, 230)), "01",
        [(255, 255, 255), (170, 170, 170), (120, 120, 120), (220, 220, 220)],
        roles={
            "danger": (255, 255, 255),
            "ok": (220, 220, 220),
            "warn": (185, 185, 185),
            "info": (155, 155, 155),
            "muted": (110, 110, 110),
            "fg": (255, 255, 255),
        },
    ),
}


def lock_rgb(p: float) -> tuple[int, int, int]:
    th = L.theme if L else THEMES["rainbow"]
    a, b, c = th.role_rgb("danger"), th.role_rgb("warn"), th.role_rgb("ok")
    x, y, u = (a, b, p / 0.5) if p < 0.5 else (b, c, (p - 0.5) / 0.5)
    return tuple(int(x[i] + (y[i] - x[i]) * u) for i in range(3))


def lock_sgr(p: float) -> str:
    return sgr(*lock_rgb(p))


# ───────────────────────── text → big art ─────────────────────────
def _render(style: str, words: list[str]):
    font, sp = FONTS[style]
    rows = None
    for wi, word in enumerate(words):
        for ch in word:
            g = font.get(ch)
            if g is None:
                continue
            rows = [""] * len(g) if rows is None else rows
            rows = [r + x for r, x in zip(rows, g)]
        if wi < len(words) - 1 and rows is not None:
            rows = [r + " " * sp for r in rows]
    return rows


def build_art(text: str, style: str, max_w: int):
    """Return centred art rows for style big/compact/ascii/mini, or None if it can't fit max_w."""
    words = text.upper().split() or ["HACK"]
    if style == "mini":
        return [truncate_width("   ".join(" ".join(w) for w in words), max_w)]
    if len(words) <= 3:
        lines = [[w] for w in words]
    else:
        lines, cur = [], []
        for w in words:
            rows = _render(style, cur + [w])
            if cur and rows and len(rows[0]) > max_w:
                lines.append(cur)
                cur = [w]
            else:
                cur = cur + [w]
        lines.append(cur)
    blocks = []
    for ln in lines:
        rows = _render(style, ln)
        if not rows or len(rows[0]) > max_w:
            return None
        blocks.append(rows)
    art_w = max(len(b[0]) for b in blocks)
    res = []
    for i, b in enumerate(blocks):
        pad = (art_w - len(b[0])) // 2
        res += [" " * pad + r + " " * (art_w - len(r) - pad) for r in b]
        if i < len(blocks) - 1:
            res.append(" " * art_w)
    return res


# ───────────────────────── layout ─────────────────────────
class Layout:
    visible = False
    panels = ()


def make_layout(args, w: int, h: int, theme: Theme):
    nb = len(BOOT_LINES)
    if ASCII_MODE:
        styles = ["ascii", "mini"]
    elif args.compact:
        styles = ["compact", "mini"]
    else:
        styles = ["big", "compact", "mini"]

    for style in styles:
        art = build_art(args.text, style, max(10, w - 2 * PAD))
        if art is None:
            continue
        o = Layout()
        o.style, o.art, o.art_w, o.art_h = style, art, max(len(r) for r in art), len(art)
        o.w, o.h, o.theme = w, h, theme
        o.row0 = 2
        o.col0 = max(1, (w - o.art_w) // 2 + 1)
        o.sep = o.row0 + o.art_h
        o.sub = o.sep + 1 if args.subtitle else None
        o.tag = (o.sub or o.sep) + 1
        o.bs = o.tag + 2
        o.progress = o.bs + nb
        o.footer = o.progress + 2
        o.prompt = o.footer + 2
        if args.quick:
            o.lock_on, need = False, o.tag + 2
        else:
            lock_need = o.bs + max(nb + 6, 10)
            o.lock_on = (not args.no_lock) and w >= UI_W + 2 and lock_need <= h
            need = lock_need if o.lock_on else o.bs + nb + 6
        if need > h:
            continue
        o.end = min(need, h)
        o.ui_col = max(1, (w - UI_W) // 2 + 1)
        o.lock_x = o.ui_col + LOCK_DX
        pw = min(28, o.col0 - PAD - 3)
        o.panels_on = (not args.quick and not args.no_panels and o.art_h >= 5 and pw >= 16)
        if o.panels_on:
            o.panel_defs = [(o.col0 - PAD - 1 - pw, pw, "hex"), (o.col0 + o.art_w + PAD + 1, pw, "scan")]
        else:
            o.panel_defs = []
        return o
    return None


# ───────────────────────── screen (changed-cells-only renderer) ─────────────────────────
class Screen:
    def __init__(self):
        self.front = {}

    def reset(self):
        self.front.clear()

    def blit(self, cells: dict):
        front = self.front
        changed = [k for k, v in cells.items() if front.get(k, BLANK) != v]
        if not changed:
            return
        changed.sort()
        buf, cr, cc, ci, cl = [], None, None, None, None
        for k in changed:
            if k[0] < 1 or k[0] > L.h or k[1] < 1 or k[1] > L.w:
                continue
            v = cells[k]
            if k[0] != cr or k[1] != cc:
                buf.append(f"{ESC}{k[0]};{k[1]}H")
            if v != BLANK:
                inten, color, ch = v
                if NO_COLOR:
                    inten, color = "", ""
                if inten != ci:
                    buf.append((RESET if not NO_COLOR else "") + inten + color)
                    ci, cl = inten, color
                elif color != cl:
                    buf.append(color)
                    cl = color
                buf.append(ch)
                front[k] = v
            else:
                buf.append(" ")
                front.pop(k, None)
            cr, cc = k[0], k[1] + 1
        if not NO_COLOR:
            buf.append(RESET)
        out("".join(buf))


def seg_cells(row: int, col: int, segs, width: int = 0) -> dict:
    """segs: [(intensity, color, text)] -> cells; width-aware blank fill."""
    d, c = {}, col
    for inten, color, text in segs:
        for ch in text:
            cw = char_width(ch)
            if cw == 0:
                continue
            if cw == 2:
                # Replace wide glyphs with narrow '?' so cell grids never drift
                ch = "?"
            d[(row, c)] = BLANK if ch == " " else (inten, color, ch)
            c += 1
    for x in range(c, col + width):
        d[(row, x)] = BLANK
    return d


# ───────────────────────── banner renderer ─────────────────────────
def draw(t=0.0, lock=None, f=0, split=0, shift=None, swap=0.0, blocks=None, flash=False, scan=False, invert=False):
    th = L.theme
    if L.style != "big":
        split = 1 if split > 1 else 0
    width = L.art_w + 2 * PAD
    gl, gr = th.ghost()
    fg = th.role("fg")
    cells = {}
    for r, line in enumerate(L.art):
        row = [None] * width
        off = shift.get(r, 0) if shift else 0
        inten = (BOLD + REV) if (invert and r % 3 == 0 and not NO_COLOR) else (DIM if (scan and r % 2) else BOLD)
        if line.strip():
            for c, ch in enumerate(line):
                if ch == " ":
                    continue
                x = PAD + c + off
                if lock is not None and f < lock[(r, c)]:
                    if 0 <= x < width:
                        row[x] = (DIM, th.sgr(random.random(), 0.85), random.choice(GLYPHS))
                    continue
                if split:
                    for d, col in ((-split, gl), (split, gr)):
                        xx = x + d
                        if 0 <= xx < width and row[xx] is None:
                            row[xx] = (inten, col, ch)
                if 0 <= x < width:
                    shown = random.choice(BLOCKS + GLYPHS) if swap and random.random() < swap else ch
                    color = fg if flash else th.sgr(c / max(1, L.art_w) * 0.85 + r * 0.018 + t)
                    row[x] = (inten, color, shown)
        for bx, ln in (blocks or {}).get(r, []):
            inv_blk = (BOLD + REV) if (random.random() < 0.25 and not NO_COLOR) else BOLD
            for x in range(bx, bx + ln):
                if 0 <= x < width:
                    row[x] = (inv_blk, th.accent(random.randrange(6)), random.choice(BLOCKS))
        base = L.col0 - PAD
        for x, v in enumerate(row):
            cells[(L.row0 + r, base + x)] = v or BLANK
    SCREEN.blit(cells)


def draw_art_block(art_lines, top_row, t=0.0, split=2, shift=None, swap=0.0, blocks=None, custom_theme=None):
    th = custom_theme or L.theme
    art_w = max(len(ln) for ln in art_lines)
    width = min(L.w, art_w + 2 * PAD)
    col0 = max(1, (L.w - art_w) // 2 + 1)
    gl, gr = th.ghost()
    cells = {}
    for r, line in enumerate(art_lines):
        row = [None] * width
        off = shift.get(r, 0) if shift else 0
        for c, ch in enumerate(line):
            if ch == " ":
                continue
            x = PAD + c + off
            if split:
                for d, col in ((-split, gl), (split, gr)):
                    xx = x + d
                    if 0 <= xx < width and row[xx] is None:
                        row[xx] = (BOLD, col, ch)
            if 0 <= x < width:
                shown = random.choice(BLOCKS + GLYPHS) if swap and random.random() < swap else ch
                row[x] = (BOLD, th.sgr(c / max(1, art_w) * 0.85 + r * 0.03 + t), shown)
        for bx, ln in (blocks or {}).get(r, []):
            for x in range(bx, bx + ln):
                if 0 <= x < width:
                    row[x] = (BOLD + (REV if not NO_COLOR else ""), th.accent(random.randrange(4)), random.choice(BLOCKS))
        base = col0 - PAD
        for x, v in enumerate(row):
            cells[(top_row + r, base + x)] = v or BLANK
    SCREEN.blit(cells)


def glitch_params(k: float, n_rows=None, width=None) -> dict:
    n = n_rows or len(L.art)
    w = width or (L.art_w + 2 * PAD)
    shift = {}
    for r in random.sample(range(n), random.randint(1, max(1, min(n, int(n * 0.72 * k) + 1)))):
        shift[r] = random.choice((-1, 1)) * random.randint(1, 2 + int(6 * k))
    blocks = {}
    for _ in range(random.randint(0, int(6 * k))):
        blocks.setdefault(random.randrange(n), []).append((random.randrange(max(1, w - 4)), random.randint(2, 14)))
    do_flash = (random.random() < 0.12 * k) and FLASH_GUARD.allow()
    return dict(
        shift=shift,
        blocks=blocks,
        split=random.randint(1, 2 + int(3 * k)),
        swap=0.04 + 0.14 * k,
        flash=do_flash,
        scan=random.random() < 0.35,
        invert=random.random() < 0.15 * k and not NO_FLASH,
    )


def tick(p: float = 0.14) -> None:
    if PEND["burst"] and L.visible:
        PEND["burst"] = False
        glitch_burst(10)
    S["t"] += DT
    S["n"] += 1
    if random.random() < p:
        draw(t=S["t"], **glitch_params(random.uniform(0.2, 0.75)))
    else:
        draw(t=S["t"], split=1)
    if L.panels_on and L.visible:
        step_panels()


# ───────────────────────── side panels ─────────────────────────
class Panel:
    SVC = [(22, "ssh"), (53, "dns"), (80, "http"), (443, "https"), (445, "smb"),
           (3306, "mysql"), (3389, "rdp"), (8080, "http-alt")]

    def __init__(self, x: int, width: int, kind: str):
        self.x, self.width, self.kind = x, width, kind
        self.addr = random.randrange(0x10000)
        self.lines = [self.gen() for _ in range(L.art_h)]

    def gen(self) -> str:
        if self.kind == "hex":
            n = max(2, min(8, (self.width - 5) // 3))
            s = "%04x " % (self.addr & 0xFFFF) + " ".join("%02x" % random.randrange(256) for _ in range(n))
            self.addr += n
            return s[:self.width]
        p, svc = random.choice(self.SVC)
        s = random.choice([
            f"{p}/tcp open {svc}", f"[-] {p}/tcp closed", f"[+] {svc} banner ok",
            f"SYN 10.0.{random.randrange(256)}.{random.randrange(256)}:{p}",
            f"ACK 192.168.1.{random.randrange(256)}", "TLS 1.3 handshake ok",
            f"GET /admin -> {random.choice((200, 301, 403, 404))}",
        ])
        return s[:self.width]

    def step(self) -> None:
        self.lines.pop(0)
        self.lines.append(self.gen())

    def cells(self) -> dict:
        th, d, n = L.theme, {}, len(self.lines)
        for i, line in enumerate(self.lines):
            v = 0.4 + 0.5 * i / max(1, n - 1)
            color = th.sgr(i / n * 0.85 + (0.5 if self.kind == "scan" else 0.0), v)
            d.update(seg_cells(L.row0 + i, self.x, [("", color, line)], width=self.width))
        return d


def init_panels() -> None:
    L.panels = [Panel(x, w, k) for x, w, k in L.panel_defs]
    for p in L.panels:
        SCREEN.blit(p.cells())


def step_panels() -> None:
    rate = 6 if LOWBW else 3
    for k, p in enumerate(L.panels):
        if S["n"] % (rate + k) == 0:
            p.step()
            SCREEN.blit(p.cells())


# ───────────────────────── UI elements (each returns cells) ─────────────────────────
def el_sep() -> dict:
    th = L.theme
    ch = "=" if ASCII_MODE else "━"
    segs = [(BOLD, th.sgr(i / max(1, L.art_w) * 0.85), ch) for i in range(L.art_w)]
    return seg_cells(L.sep, L.col0, segs)


def _centered(row: int, text: str, n: int, scr: bool, inten: str = BOLD) -> dict:
    th = L.theme
    text = truncate_width(text, max(1, L.w - 4))
    col = center_col(text, L.w)
    segs = [(inten, th.sgr(k / max(1, len(text)) * 0.85), text[k]) for k in range(min(n, len(text)))]
    if scr and n < len(text) and text[n] != " ":
        segs.append((BOLD, th.accent(random.randrange(6)), random.choice(GLYPHS)))
    return seg_cells(row, col, segs, width=display_width(text))


def el_subtitle() -> dict:
    t = f"[ {A.subtitle} ]"
    return _centered(L.sub, t, len(t), False)


def el_tag(n: int, scr: bool = False) -> dict:
    prefix = ">> " if ASCII_MODE else "» "
    return _centered(L.tag, prefix + TAG, n, scr, "")


def el_boot(i: int, spin=None) -> dict:
    th, label = L.theme, BOOT_LINES[i][:34]
    color = th.accent(i * 2 + 1)
    if spin is None:
        segs = [(BOLD, th.role("ok"), "[ OK ] "), (BOLD, color, label)]
    else:
        segs = [("", th.role("info"), f"[ {FRAMES[spin % len(FRAMES)]} ] "), ("", color, label + "...")]
    return seg_cells(L.bs + i, L.ui_col, segs, width=44)


def el_progress(p: float, width: int = 24) -> dict:
    th, n = L.theme, int(p * width)
    fill_ch = "#" if ASCII_MODE else "█"
    empty_ch = "." if ASCII_MODE else "░"
    segs = [(BOLD, th.role("info"), "Scope check ")]
    segs += [(BOLD, th.sgr(j / width * 0.85), fill_ch) for j in range(n)]
    segs += [("", th.role("muted"), empty_ch * (width - n)), (BOLD, th.sgr(p * 0.85), f" {int(p * 100):3d}%")]
    return seg_cells(L.progress, L.ui_col, segs, width=44)


def el_footer(n: int, scr: bool = False) -> dict:
    th = L.theme
    segs = [(BOLD, th.sgr(k / max(1, len(FOOTER)) * 0.85), FOOTER[k]) for k in range(n)]
    if scr and n < len(FOOTER) and FOOTER[n] != " ":
        segs.append((BOLD, th.accent(random.randrange(6)), random.choice(GLYPHS)))
    return seg_cells(L.footer, L.ui_col, segs, width=44)


def el_prompt(text: str = "", cursor: bool = False) -> dict:
    th = L.theme
    user, _host = get_user_host()
    cur_ch = "_" if ASCII_MODE else "█"
    segs = [
        (BOLD, th.role("ok"), user),
        ("", th.role("info"), "@"),
        (BOLD, th.accent(1), "ethical-hacking"),
        ("", th.accent(0), ":~$ "),
        (BOLD, th.role("fg"), text),
        (BOLD, th.role("ok"), cur_ch if cursor else " "),
    ]
    return seg_cells(L.prompt, L.ui_col, segs, width=44)


SH_CLOSED_UNI = ["  ▄█▀▀▀█▄  ", "  █     █  ", "  █     █  "]
SH_OPEN_UNI = ["  ▄█▀▀▀▀▄  ", "  █        ", "  █        ", "  █        "]
BODY_UNI = ["█▀▀▀▀▀▀▀▀▀█", "█    ▄    █", "█   ███   █", "█    █    █", "▀█████████▀"]

SH_CLOSED_ASC = ["  .-----.  ", "  |     |  ", "  |     |  "]
SH_OPEN_ASC = ["  .-----.  ", "  |        ", "  |        ", "  |        "]
BODY_ASC = ["+---------+", "|    .    |", "|   ###   |", "|    |    |", "'---------'"]


def lock_cells(frame: int, color: str, dx: int = 0, row0=None, col0=None) -> dict:
    sh_c = SH_CLOSED_ASC if ASCII_MODE else SH_CLOSED_UNI
    sh_o = SH_OPEN_ASC if ASCII_MODE else SH_OPEN_UNI
    body = BODY_ASC if ASCII_MODE else BODY_UNI
    canvas = [" " * LOCK_W] * 9
    if frame == 0:
        canvas[1:4] = sh_c
    elif frame == 1:
        canvas[0:3] = sh_c
    else:
        canvas[0:4] = sh_o
    canvas[4:9] = body
    r_base = L.bs if row0 is None else row0
    c_base = L.lock_x if col0 is None else col0
    cells = {}
    for r, line in enumerate(canvas):
        row = r_base + r
        for x in range(-2, LOCK_W + 2):
            cells[(row, c_base + x)] = BLANK
        for c, ch in enumerate(line):
            if ch != " ":
                cells[(row, c_base + c + dx)] = (BOLD, color, ch)
    return cells


def label_cells(text: str, color: str) -> dict:
    row = L.bs + 9 if L.lock_on else min(L.h, L.prompt + 1)
    cx = L.lock_x + LOCK_W // 2 if L.lock_on else L.ui_col + 10
    cells = {(row, x): BLANK for x in range(cx - 10, cx + 11)}
    s = f"[ {text} ]"
    for i, ch in enumerate(s):
        if ch != " ":
            cells[(row, cx - len(s) // 2 + i)] = (BOLD, color, ch)
    return cells


def paint_ui() -> None:
    """Static 'finished' state — also used to recolor everything when the theme changes."""
    th = L.theme
    SCREEN.blit(el_sep())
    if L.sub:
        SCREEN.blit(el_subtitle())
    prefix = ">> " if ASCII_MODE else "» "
    SCREEN.blit(el_tag(len(prefix + TAG)))
    if not A.quick:
        for i in range(len(BOOT_LINES)):
            SCREEN.blit(el_boot(i))
        SCREEN.blit(el_progress(1.0))
        SCREEN.blit(el_footer(len(FOOTER)))
        SCREEN.blit(el_prompt("", True))
        if L.lock_on:
            SCREEN.blit(lock_cells(2, lock_sgr(1.0)))
        SCREEN.blit(label_cells("ACCESS GRANTED", th.role("ok")))
    if L.panels_on and L.panels:
        for p in L.panels:
            SCREEN.blit(p.cells())


# ───────────────────────── shared flash & box helpers ─────────────────────────
def flash_once(bg_rgb_t: tuple[int, int, int], fg_rgb_t: tuple[int, int, int], msg: str, duration: float = 0.14) -> None:
    """Single short flash frame capped by FlashGuard (<= 3 flashes/sec)."""
    if FF or NO_FLASH or not FLASH_GUARD.allow():
        return
    fill = (bg_sgr(*bg_rgb_t) + sgr(*fg_rgb_t) + BOLD) if not NO_COLOR else BOLD
    mid = max(1, L.h // 2)
    msg_t = truncate_width(msg, max(1, L.w - 2))
    pad_l = max(0, (L.w - display_width(msg_t)) // 2)
    pad_r = max(0, L.w - pad_l - display_width(msg_t))
    line = (" " * pad_l) + msg_t + (" " * pad_r)
    buf = [f"{goto(mid, 1)}{fill}{line}{RESET if not NO_COLOR else ''}"]
    out("".join(buf))
    sleep(min(duration, 0.18))


def draw_frame_box(top: int, left: int, bw: int, bh: int, border_col: str, title_txt: str) -> None:
    tl, tr, bl, br, hz, vt = ("+", "+", "+", "+", "-", "|") if ASCII_MODE else ("╔", "╗", "╚", "╝", "═", "║")
    cells = {}
    cells.update(seg_cells(top, left, [(BOLD, border_col, tl + hz * (bw - 2) + tr)]))
    cells.update(seg_cells(top + bh - 1, left, [(BOLD, border_col, bl + hz * (bw - 2) + br)]))
    for r in range(top + 1, top + bh - 1):
        cells[(r, left)] = (BOLD, border_col, vt)
        cells[(r, left + bw - 1)] = (BOLD, border_col, vt)
    t = truncate_width(title_txt, max(1, bw - 4))
    t_col = left + max(1, (bw - display_width(t)) // 2)
    cells.update(seg_cells(top + 1, t_col, [(BOLD + (REV if not NO_COLOR else ""), border_col, t)], width=display_width(t)))
    SCREEN.blit(cells)


# ───────────────────────── OPENER 1: CLASSIC (Matrix Rain) ─────────────────────────
def opener_classic() -> None:
    w, h, th = L.w, L.h, L.theme
    cols = max(1, w - 1)
    drops = [random.randint(-h, 0) for _ in range(cols)]
    speed = [random.choice((1, 1, 2)) for _ in range(cols)]
    base = [(random.choice(NEON_HUES) + random.uniform(-0.03, 0.03)) if th.stops is None else random.random()
            for _ in range(cols)]
    fg, tail = th.role("fg"), 10
    gl = KATA if ASCII_MODE else th.glyphs
    end = now() + 1.6 / SPEED
    while now() < end and not FF and not RESIZED:
        buf = []
        for x in range(cols):
            y = drops[x]
            if 0 <= y < h:
                buf.append(f"{goto(y + 1, x + 1)}{BOLD}{fg}{random.choice(gl)}{RESET if not NO_COLOR else ''}")
            if 0 <= y - 1 < h:
                buf.append(f"{goto(y, x + 1)}{th.sgr(base[x])}{random.choice(gl)}{RESET if not NO_COLOR else ''}")
            if 0 <= y - 4 < h:
                buf.append(f"{goto(y - 3, x + 1)}{th.sgr(base[x], 0.5)}{random.choice(gl)}{RESET if not NO_COLOR else ''}")
            if 0 <= y - tail < h:
                buf.append(f"{goto(y - tail + 1, x + 1)} ")
            drops[x] += speed[x]
            if drops[x] - tail > h and random.random() > 0.9:
                drops[x] = random.randint(-8, 0)
        out("".join(buf))
        sleep(0.04)


# ───────────────────────── OPENER 2: BREACH (Themed "YOU GOT HACKED") ─────────────────────────
def opener_breach() -> None:
    th = L.theme
    user, host = get_user_host()
    danger = th.role("danger")
    warn = th.role("warn")
    info = th.role("info")
    ok = th.role("ok")
    fg = th.role("fg")
    muted = th.role("muted")

    # Act 1: Fake prompt hijacked
    out(f"{goto(2, 2)}{BOLD}{ok}{user}@{host}{RESET if not NO_COLOR else ''}:{info}~{RESET if not NO_COLOR else ''}$ ")
    sleep(0.18)
    for ch in "ls -la":
        if FF or RESIZED:
            return
        out(ch)
        sleep(0.05)
    sleep(0.14)
    beep()
    out(f" {BOLD}{danger}^C^C  !! SEGMENTATION FAULT (CORE DUMPED) !!{RESET if not NO_COLOR else ''}")
    sleep(0.18)

    alerts = [
        (danger, "[ALERT]  UNAUTHORIZED RING-0 SYSCALL HOOK ON PID 0x0539"),
        (warn,   "[WARN ]  MEMORY PROTECTION BYPASSED :: ASLR=OFF :: NX=OFF"),
        (info,   "[BREACH] REVERSE SHELL -> 198.51.100.42:4444 [TLS]"),
        (ok,     "[ROOT ]  ESCALATING... uid=0(root) gid=0(root)"),
        (danger, "[CRIT ]  TERMINAL SESSION HIJACKED"),
    ]
    row = 4
    for col, msg in alerts:
        if FF or RESIZED or row >= L.h - 2:
            break
        out(f"{goto(row, 2)}{BOLD}{col}{truncate_width(msg, L.w - 3)}{RESET if not NO_COLOR else ''}")
        row += 1
        sleep(0.11)

    # Act 2: Colorful hex dump cascade
    dump_rows = min(10, max(3, L.h - row - 1))
    for i in range(dump_rows):
        if FF or RESIZED:
            return
        addr = 0x7FFD0000 + i * 0x10 + random.randint(0, 15)
        raw = " ".join(f"{random.randint(0, 255):02X}" for _ in range(8))
        asc = "".join(random.choice(GLYPHS) for _ in range(8))
        col = th.accent(i)
        tag = random.choice(("OVERFLOW", "INJECTED", "HOOK_OK ", "ROOTKIT ", "DECRYPT "))
        line = f"{muted}0x{addr:08X}{RESET if not NO_COLOR else ''}  {col}{raw}{RESET if not NO_COLOR else ''}  {BOLD}{fg}|{asc}|{RESET if not NO_COLOR else ''}  {BOLD}{danger}[{tag}]{RESET if not NO_COLOR else ''}"
        out(f"{goto(row + i, 2)}{line}")
        sleep(0.032)

    # Act 3: Single short flash frame (capped at <= 3/sec) + glitching skull
    beep()
    flash_once(th.role_rgb("danger"), th.role_rgb("fg"), "[!] SYSTEM BREACHED — YOU GOT HACKED [!]", 0.14)

    out(CLEAR)
    SCREEN.reset()
    skull = SKULL_ASCII if ASCII_MODE else SKULL_ART
    skull_top = max(2, (L.h - len(skull) - 4) // 2)
    bar_row = min(L.h - 2, skull_top + len(skull) + 1)
    warn_row = min(L.h - 1, bar_row + 1)
    fill_ch = "#" if ASCII_MODE else "█"
    empty_ch = "." if ASCII_MODE else "░"

    for f in range(18):
        if FF or RESIZED:
            return
        k = 0.8 if f % 4 == 0 else 0.35
        gp = glitch_params(k, n_rows=len(skull), width=len(skull[0]) + 2 * PAD)
        draw_art_block(skull, skull_top, t=f * 0.08, split=gp["split"],
                       shift=gp["shift"], swap=gp["swap"], blocks=gp["blocks"], custom_theme=th)
        pct = min(99, int(((f + 1) / 18) * 100))
        bw = min(28, max(12, L.w - 30))
        filled = int((pct / 100) * bw)
        txt = f"UPLOADING PAYLOAD [{fill_ch * filled}{empty_ch * (bw - filled)}] {pct:02d}%"
        SCREEN.blit(seg_cells(bar_row, center_col(txt, L.w), [
            (BOLD, danger, "UPLOADING PAYLOAD "),
            (BOLD, warn, "["),
            (BOLD, info, fill_ch * filled),
            (DIM, muted, empty_ch * (bw - filled)),
            (BOLD, warn, "] "),
            (BOLD, fg, f"{pct:02d}%"),
        ], width=display_width(txt)))
        wt = "[!] SYSTEM COMPROMISED — YOU GOT HACKED [!]" if f % 2 == 0 else "[*] RELAX — AUTHORIZED ETHICAL HACKING [*]"
        SCREEN.blit(seg_cells(warn_row, center_col(wt, L.w), [
            (BOLD + (REV if not NO_COLOR else ""), danger if f % 2 == 0 else ok, wt)
        ], width=display_width(wt) + 2))
        sleep(0.065)

    # Single calm reveal flash frame
    beep()
    flash_once(th.role_rgb("ok"), (0, 0, 0), ">> SIGNAL RESTORED — ETHICAL HACKING MODE <<", 0.14)


# ───────────────────────── OPENER 3: RANSOM (Crypto-Locker + Keycracker) ─────────────────────────
def opener_ransom() -> None:
    th = L.theme
    danger, warn, info = th.role("danger"), th.role("warn"), th.role("info")
    ok, fg, muted = th.role("ok"), th.role("fg"), th.role("muted")
    fill_ch = "#" if ASCII_MODE else "█"
    empty_ch = "." if ASCII_MODE else "░"
    fake_files = [
        "/etc/shadow.aes256", "~/Documents/ctf_writeups.enc", "~/.ssh/id_ed25519.locked",
        "/var/log/auth.log.enc", "~/Projects/zero_day.py.locked", "~/.config/fish/config.fish.enc",
        "/opt/lab/payloads.enc", "~/Desktop/notes_backup.txt.locked",
    ]
    bw = min(68, L.w - 4)
    bh = min(19, L.h - 4)
    top = max(2, (L.h - bh) // 2)
    left = max(2, (L.w - bw) // 2 + 1)
    lock_r, lock_c = top + 3, left + (bw - LOCK_W) // 2

    beep()
    draw_frame_box(top, left, bw, bh, danger, " [!] AES-256-GCM CRYPTO-LOCKER ENGAGED [!] ")

    for f in range(16):
        if FF or RESIZED:
            return
        dx = random.choice((-1, 0, 1)) if f % 2 == 0 else 0
        SCREEN.blit(lock_cells(0, danger if f % 3 else fg, dx=dx, row0=lock_r, col0=lock_c))
        fname = fake_files[f % len(fake_files)][:bw - 18]
        SCREEN.blit(seg_cells(top + bh - 5, left + 3, [(BOLD, warn, f"LOCKING: {fname}")], width=bw - 6))
        pct = min(98, int((f + 1) / 16 * 99))
        pb = min(30, bw - 22)
        fl = int(pct / 100 * pb)
        SCREEN.blit(seg_cells(top + bh - 3, left + 3, [
            (BOLD, danger, "ENCRYPT "), (BOLD, danger, fill_ch * fl),
            (DIM, muted, empty_ch * (pb - fl)), (BOLD, fg, f" {pct:2d}%"),
        ], width=bw - 6))
        sleep(0.06)

    beep()
    draw_frame_box(top, left, bw, bh, info, " >> WHITE-HAT KEYCRACKER INTERCEPTED << ")
    for f in range(14):
        if FF or RESIZED:
            return
        key_hex = "".join(f"{random.randint(0, 255):02X}" for _ in range(8))
        p = (f + 1) / 14
        col = th.sgr(f * 0.09)
        SCREEN.blit(lock_cells(1 if p > 0.7 else 0, lock_sgr(p), dx=random.choice((-1, 0, 1)), row0=lock_r, col0=lock_c))
        SCREEN.blit(seg_cells(top + bh - 5, left + 3, [(BOLD, info, "BRUTE-FORCE KEY: "), (BOLD, col, f"0x{key_hex}")], width=bw - 6))
        pb = min(30, bw - 22)
        fl = int(p * pb)
        SCREEN.blit(seg_cells(top + bh - 3, left + 3, [
            (BOLD, ok, "DECRYPT "), (BOLD, col, fill_ch * fl),
            (DIM, muted, empty_ch * (pb - fl)), (BOLD, fg, f" {int(p * 100):3d}%"),
        ], width=bw - 6))
        sleep(0.055)

    SCREEN.blit(lock_cells(2, ok, dx=0, row0=lock_r, col0=lock_c))
    draw_frame_box(top, left, bw, bh, ok, " [OK] KEY CRACKED — SYSTEM LIBERATED [OK] ")
    sleep(0.24)
    flash_once(th.role_rgb("ok"), (0, 0, 0), "[OK] ALL FILES SAFE — ETHICAL HACKING MODE [OK]", 0.12)


# ───────────────────────── OPENER 4: RADAR (Polar Recon Sweep) ─────────────────────────
def opener_radar() -> None:
    th = L.theme
    cx, cy = L.w // 2, L.h // 2
    rad_y = max(5, min(9, (L.h - 6) // 2))
    rad_x = int(rad_y * 2.1)
    dim_ring = th.role("muted")
    fg, danger, ok = th.role("fg"), th.role("danger"), th.role("ok")
    dot_ch = "." if ASCII_MODE else "·"
    hz_ch, vt_ch, cr_ch = ("-", "|", "+") if ASCII_MODE else ("─", "│", "┼")
    hi_ch, md_ch, lo_ch = ("#", "+", ".") if ASCII_MODE else ("▓", "▒", "░")
    blip_ch = "O" if ASCII_MODE else "◉"

    blips = [(random.uniform(0, math.tau), random.uniform(0.3, 0.85)) for _ in range(5)]
    steps = 28
    for step in range(steps):
        if FF or RESIZED:
            return
        sweep = (step / steps) * math.tau * 1.4
        cells = {}
        for dy in range(-rad_y, rad_y + 1):
            for dx in range(-rad_x, rad_x + 1):
                nx, ny = dx / rad_x, dy / rad_y
                d = math.hypot(nx, ny)
                r, c = cy + dy, cx + dx
                if d > 1.03:
                    continue
                if abs(d - 1.0) < 0.08 or abs(d - 0.55) < 0.06:
                    cells[(r, c)] = (DIM, dim_ring, dot_ch)
                elif dx == 0 or dy == 0:
                    cells[(r, c)] = (DIM, dim_ring, cr_ch if (dx == 0 and dy == 0) else (vt_ch if dx == 0 else hz_ch))
                else:
                    cells[(r, c)] = BLANK

                ang = math.atan2(ny, nx) % math.tau
                diff = (sweep - ang) % math.tau
                if diff < 0.14 and d <= 0.98:
                    cells[(r, c)] = (BOLD, fg, hi_ch)
                elif diff < 0.75 and d <= 0.98:
                    fade = 1.0 - (diff / 0.75)
                    cells[(r, c)] = (BOLD if fade > 0.5 else DIM, th.sgr(step * 0.03 + d * 0.4, max(0.3, fade)), md_ch if fade > 0.5 else lo_ch)

        for ang, dist in blips:
            bx = cx + int(math.cos(ang) * dist * rad_x)
            by = cy + int(math.sin(ang) * dist * rad_y)
            if (sweep - ang) % math.tau < 1.5:
                cells[(by, bx)] = (BOLD, danger if step > steps - 8 else ok, blip_ch)

        status = (
            f"[ TARGET LOCKED: {A.text.upper()} — ENGAGING GLITCH MATRIX ]"
            if step >= steps - 7
            else f"[ RECON RADAR :: SUBNET 10.13.37.0/24 :: {int(step / steps * 100):2d}% ]"
        )
        status = truncate_width(status, L.w - 4)
        cells.update(seg_cells(min(L.h - 1, cy + rad_y + 2), center_col(status, L.w),
                               [(BOLD, ok if step >= steps - 7 else th.sgr(step * 0.04), status)],
                               width=display_width(status) + 2))
        SCREEN.blit(cells)
        sleep(0.05)

    flash_once(th.role_rgb("info"), (0, 0, 0), f"(*) TARGET LOCKED: {A.text.upper()} (*)", 0.12)


# ───────────────────────── OPENER 5: SCAN (nmap-style scan table) ─────────────────────────
def opener_scan() -> None:
    th = L.theme
    ok, warn, info, danger, muted = th.role("ok"), th.role("warn"), th.role("info"), th.role("danger"), th.role("muted")
    bw = min(74, L.w - 4)
    left = max(2, (L.w - bw) // 2 + 1)
    top = max(2, (L.h - 16) // 2)

    hdr = f"nmap -sV -sC --open 10.13.37.42"
    SCREEN.blit(seg_cells(top, left, [(BOLD, info, "$ "), (BOLD, th.role("fg"), hdr)]))
    sleep(0.2)
    SCREEN.blit(seg_cells(top + 1, left, [(DIM, muted, "Starting Nmap 7.95 ( https://nmap.org ) — authorized lab scope")]))
    sleep(0.2)
    SCREEN.blit(seg_cells(top + 3, left, [(BOLD, th.accent(1), "PORT      STATE     SERVICE     VERSION")]))
    sep_ch = "-" if ASCII_MODE else "─"
    SCREEN.blit(seg_cells(top + 4, left, [(DIM, muted, sep_ch * min(bw, 60))]))

    rows = [
        ("22/tcp",   "open",     ok,     "ssh",       "OpenSSH 9.6p1 (key-only)"),
        ("53/tcp",   "open",     ok,     "domain",    "Unbound 1.19 (DNSSEC)"),
        ("80/tcp",   "open",     warn,   "http",      "nginx 1.24 -> 301 https"),
        ("443/tcp",  "open",     ok,     "ssl/http",  "TLSv1.3 / HSTS enabled"),
        ("445/tcp",  "filtered", warn,   "microsoft", "firewall drop (policy)"),
        ("3306/tcp", "closed",   danger, "mysql",     "loopback bound only"),
        ("8080/tcp", "open",     info,   "http-alt",  "Lab API v2.4 (auth req)"),
    ]
    for idx, (port, state, scol, svc, ver) in enumerate(rows):
        if FF or RESIZED or top + 5 + idx >= L.h - 2:
            break
        SCREEN.blit(seg_cells(top + 5 + idx, left, [
            (BOLD, th.sgr(idx * 0.14), f"{port:<10}"),
            (BOLD, scol, f"{state:<10}"),
            (BOLD, th.role("fg"), f"{svc:<12}"),
            ("", muted, truncate_width(ver, max(8, bw - 34))),
        ]))
        sleep(0.16)

    summary = "Nmap done: 1 IP address (1 host up) scanned in 1.42 seconds"
    SCREEN.blit(seg_cells(min(L.h - 1, top + 13), left, [(BOLD, ok, truncate_width(summary, bw))]))
    sleep(0.35)


# ───────────────────────── OPENER 6: SQLI (Typed SQLi hitting a WAF) ─────────────────────────
def opener_sqli() -> None:
    th = L.theme
    ok, warn, info, danger, muted, fg = (
        th.role("ok"), th.role("warn"), th.role("info"), th.role("danger"), th.role("muted"), th.role("fg")
    )
    bw = min(72, L.w - 4)
    bh = min(15, L.h - 4)
    top = max(2, (L.h - bh) // 2)
    left = max(2, (L.w - bw) // 2 + 1)

    draw_frame_box(top, left, bw, bh, info, " [ LAB: SQLi vs WAF DEFENSE ] ")
    prefix = "GET /login?user="
    payload = "' OR 1=1-- -"
    row_req = top + 3
    SCREEN.blit(seg_cells(row_req, left + 3, [(BOLD, muted, "REQ > "), (BOLD, info, prefix)]))
    typed = ""
    for ch in payload:
        if FF or RESIZED:
            return
        typed += ch
        SCREEN.blit(seg_cells(row_req, left + 3 + len("REQ > ") + len(prefix),
                              [(BOLD, warn, typed + ("_" if ASCII_MODE else "█"))], width=len(payload) + 2))
        sleep(0.065)
    sleep(0.18)

    beep()
    logs = [
        (warn,   "WAF > inspecting query string... [ModSecurity CRS 4.x]"),
        (danger, "WAF > MATCH rule 942100: SQL Injection Attack Detected"),
        (danger, "HTTP/1.1 403 Forbidden  ::  event_id=LAB-9421-0042"),
        (ok,     "FIX > use parameterized queries: cursor.execute(sql, (user,))"),
        (ok,     "[OK] Attack logged, blocked & remediated cleanly"),
    ]
    for i, (col, msg) in enumerate(logs):
        if FF or RESIZED or top + 5 + i >= top + bh - 1:
            break
        SCREEN.blit(seg_cells(top + 5 + i, left + 3, [(BOLD, col, truncate_width(msg, bw - 6))]))
        sleep(0.22)
    flash_once(th.role_rgb("danger"), th.role_rgb("fg"), "[403] WAF BLOCKED SQLi — USE PARAMETERIZED QUERIES", 0.14)
    sleep(0.22)


# ───────────────────────── OPENER 7: BIOS (POST Boot Sequence) ─────────────────────────
def opener_bios() -> None:
    th = L.theme
    ok, warn, info, muted, fg = th.role("ok"), th.role("warn"), th.role("info"), th.role("muted"), th.role("fg")
    left = max(2, (L.w - min(72, L.w - 4)) // 2 + 1)
    top = 2
    max_w = L.w - left - 1

    SCREEN.blit(seg_cells(top, left, [(BOLD, info, "EHB-BIOS v4.2 (C) Ethical Security Lab — POST Mode")]))
    SCREEN.blit(seg_cells(top + 1, left, [(DIM, muted, truncate_width("CPU: Virtual Research Core @ 4.20GHz   AVX2  NX  SMEP  SMAP", max_w))]))
    sleep(0.18)

    # Fast RAM check counter
    for mb in range(4096, 65537, 8192):
        if FF or RESIZED:
            return
        SCREEN.blit(seg_cells(top + 3, left, [
            (BOLD, fg, "Memory Test : "), (BOLD, ok, f"{mb:5d} MB OK")
        ], width=30))
        sleep(0.05)

    checks = [
        ("Secure Boot",        "ENABLED",   ok),
        ("ASLR / PIE",         "STRICT",    ok),
        ("Signed Scope File",  "VERIFIED",  ok),
        ("Outbound Telemetry", "DISABLED",  warn),
        ("Lab Sandbox Net",    "ISOLATED",  info),
        ("Audit Logging",      "ACTIVE",    ok),
    ]
    for i, (k, v, col) in enumerate(checks):
        if FF or RESIZED or top + 5 + i >= L.h - 2:
            break
        dots = "." * max(2, 26 - len(k))
        SCREEN.blit(seg_cells(top + 5 + i, left, [
            ("", fg, f"{k} "), (DIM, muted, f"{dots} "), (BOLD, col, f"[ {v} ]")
        ]))
        sleep(0.12)

    SCREEN.blit(seg_cells(min(L.h - 1, top + 12), left, [(BOLD, info, "Booting ETHICAL HACKING runtime...")]))
    sleep(0.28)


# ───────────────────────── OPENER REGISTRY ─────────────────────────
@dataclass(frozen=True)
class OpenerMeta:
    fn: Callable[[], None]
    min_w: int
    min_h: int
    duration: float
    flashes: int
    desc: str


OPENER_REGISTRY: dict[str, OpenerMeta] = {
    "classic": OpenerMeta(opener_classic, 40, 12, 1.6, 0, "Matrix digital rain"),
    "breach":  OpenerMeta(opener_breach,  60, 22, 3.8, 2, "Hijacked prompt, hex dump & skull twist"),
    "ransom":  OpenerMeta(opener_ransom,  56, 20, 3.4, 1, "Crypto-locker shattered by keycracker"),
    "radar":   OpenerMeta(opener_radar,   56, 20, 2.5, 1, "Polar recon sweep with target lock"),
    "scan":    OpenerMeta(opener_scan,    64, 18, 2.2, 0, "nmap-style port & service scan table"),
    "sqli":    OpenerMeta(opener_sqli,    64, 18, 2.6, 1, "Typed SQLi payload blocked by WAF"),
    "bios":    OpenerMeta(opener_bios,    60, 18, 2.0, 0, "BIOS/POST boot & security checks"),
}
MODES = tuple(OPENER_REGISTRY.keys())


def resolve_opener(name: str, w: int, h: int) -> str:
    """Fall back to 'classic' if the terminal is smaller than the opener's minimum size."""
    meta = OPENER_REGISTRY.get(name, OPENER_REGISTRY["classic"])
    if w < meta.min_w or h < meta.min_h:
        return "classic"
    return name


def pick_show_mode() -> str:
    """Support --mode random, single name, or comma-separated list with no immediate repeats."""
    global LAST_SHOW
    if A.quick:
        LAST_SHOW = "classic"
        return "classic"
    raw = (A.mode or "random").strip().lower()
    if raw == "random":
        pool = list(MODES)
    else:
        pool = [m.strip() for m in raw.split(",") if m.strip() in OPENER_REGISTRY]
        if not pool:
            pool = list(MODES)
    eligible = [m for m in pool if L.w >= OPENER_REGISTRY[m].min_w and L.h >= OPENER_REGISTRY[m].min_h]
    if not eligible:
        eligible = ["classic"]
    if len(eligible) > 1 and LAST_SHOW in eligible:
        choices = [m for m in eligible if m != LAST_SHOW]
    else:
        choices = eligible
    chosen = random.choice(choices)
    LAST_SHOW = chosen
    return chosen


# ───────────────────────── banner sequences ─────────────────────────
def decrypt_reveal(frames: int = 38) -> None:
    lock = {}
    for r, line in enumerate(L.art):
        for c, ch in enumerate(line):
            if ch != " ":
                lock[(r, c)] = int(c / max(1, L.art_w) * frames * 0.7) + random.randint(0, int(frames * 0.3))
    for f in range(frames + 1):
        if RESIZED:
            return
        S["t"] += 0.02
        draw(t=S["t"], lock=lock, f=f, split=2 if f > frames * 0.55 else 0, swap=0.03 if f > frames * 0.5 else 0)
        sleep(0.032)


def glitch_burst(frames: int = 28) -> None:
    for i in range(frames):
        if RESIZED:
            return
        S["t"] += 0.02
        k = 0.35 + 0.65 * abs(math.sin(i / max(1, frames) * math.pi * 1.6))
        if random.random() < 0.2:
            draw(t=S["t"], split=1)
        else:
            draw(t=S["t"], **glitch_params(k))
        sleep(random.uniform(0.022, 0.075))
    draw(t=S["t"], split=1)


def typewriter(builder, n: int, delay: float) -> None:
    for i in range(n + 1):
        if RESIZED:
            return
        if i < n:
            SCREEN.blit(builder(i, True))
            sleep(delay * 0.6)
        SCREEN.blit(builder(i, False))
        sleep(delay)
        if i % 5 == 0:
            tick()


def grant() -> None:
    th = L.theme
    g, fg = th.role("ok"), th.role("fg")
    if L.lock_on:
        for fr, p in ((0, 0.75), (1, 0.9), (2, 1.0)):
            if RESIZED:
                return
            SCREEN.blit(lock_cells(fr, lock_sgr(p)))
            tick()
            sleep(0.13)
    for i in range(8):
        if RESIZED:
            return
        SCREEN.blit(label_cells("ACCESS GRANTED", fg if i % 2 == 0 else g))
        if i % 3 == 0:
            draw(t=S["t"], **glitch_params(0.7))
        else:
            draw(t=S["t"], split=1)
        sleep(0.065)
    SCREEN.blit(label_cells("ACCESS GRANTED", g))


def egg() -> None:
    """Hidden: type 'sudo' in --demo mode."""
    th = L.theme
    red, fg = th.role("danger"), th.role("fg")
    if L.lock_on:
        SCREEN.blit(lock_cells(0, red))
    for i in range(10):
        if RESIZED:
            return
        SCREEN.blit(label_cells("ACCESS DENIED", fg if i % 2 == 0 else red))
        if L.lock_on:
            SCREEN.blit(lock_cells(0, red, random.choice((-1, 0, 1))))
        draw(t=S["t"], **(glitch_params(0.8) if i % 2 == 0 else {"split": 2}))
        sleep(0.07)
    cmd = "sudo ./authorize --scope signed"
    for n in range(len(cmd) + 1):
        if RESIZED:
            return
        SCREEN.blit(el_prompt(cmd[:n], True))
        tick()
        sleep(0.03)
    sleep(0.22)
    grant()
    SCREEN.blit(el_prompt("", True))


def boot_sequence() -> None:
    th = L.theme
    red = th.role("danger")
    if L.lock_on:
        SCREEN.blit(lock_cells(0, red))
    SCREEN.blit(label_cells("LOCKED", red))
    for i in range(len(BOOT_LINES)):
        for s in range(10):
            if RESIZED:
                return
            SCREEN.blit(el_boot(i, s))
            tick()
            sleep(0.05)
        SCREEN.blit(el_boot(i))
        if i == 1:
            glitch_burst(8)
    for i in range(25):
        if RESIZED:
            return
        p = i / 24
        SCREEN.blit(el_progress(p))
        if L.lock_on:
            SCREEN.blit(lock_cells(0, lock_sgr(p * 0.6), random.choice((-1, 0, 1)) if random.random() < 0.35 else 0))
        tick(0.2)
        sleep(random.uniform(0.01, 0.05))
    grant()


def run_opener_only(mode_name: str) -> None:
    """Play only the opener animation and cleanly restore the finished banner UI."""
    global ACTIVE_SHOW
    ACTIVE_SHOW = resolve_opener(mode_name, L.w, L.h)
    L.visible = False
    FLASH_GUARD.reset()
    out(CLEAR)
    SCREEN.reset()
    OPENER_REGISTRY[ACTIVE_SHOW].fn()
    out(CLEAR)
    SCREEN.reset()
    draw(t=S["t"], split=1)
    L.visible = True
    if L.panels_on:
        init_panels()
    paint_ui()


def intro(forced_mode=None) -> None:
    global MODE, FF, ACTIVE_SHOW
    FF, MODE = False, ("quick" if A.quick else "intro")
    chosen = forced_mode or pick_show_mode()
    ACTIVE_SHOW = resolve_opener(chosen, L.w, L.h)
    FLASH_GUARD.reset()
    L.visible = False
    out(CLEAR)
    SCREEN.reset()
    if not A.quick:
        OPENER_REGISTRY[ACTIVE_SHOW].fn()
        out(CLEAR)
        SCREEN.reset()
    decrypt_reveal(18 if A.quick else 36)
    L.visible = True
    if L.panels_on:
        init_panels()
    glitch_burst(8 if A.quick else 24)
    SCREEN.blit(el_sep())
    if L.sub:
        SCREEN.blit(el_subtitle())
    prefix = ">> " if ASCII_MODE else "» "
    typewriter(el_tag, len(prefix + TAG), 0.004 if A.quick else 0.018)
    if not A.quick:
        boot_sequence()
        typewriter(el_footer, len(FOOTER), 0.022)
        for i in range(4):
            if RESIZED:
                return
            SCREEN.blit(el_prompt("", i % 2 == 0))
            for _ in range(3):
                tick(0.2)
                sleep(0.09)
        SCREEN.blit(el_prompt("", True))
        glitch_burst(10)
    FF = False


def relayout_if_resized() -> bool:
    """Handle SIGWINCH: rebuild layout for new terminal size."""
    global RESIZED, L
    if not RESIZED or VIRTUAL:
        return False
    RESIZED = False
    w, h = shutil.get_terminal_size((80, 24))
    new_l = make_layout(A, w, h, L.theme)
    if new_l is not None:
        L = new_l
        out(CLEAR)
        SCREEN.reset()
        draw(t=S["t"], split=1)
        if L.panels_on:
            init_panels()
        paint_ui()
        return True
    return False


def live() -> None:
    """--demo: SPACE/g glitch, t theme, m swap opener only, q quit (+ hidden 'sudo')."""
    global MODE
    MODE = "live"
    names = list(THEMES)

    def draw_hint():
        hint = f"[SPACE] glitch  [t] theme  [m] opener ({ACTIVE_SHOW})  [q] quit"
        SCREEN.blit(seg_cells(L.h, 2, [(DIM, L.theme.role("muted"), truncate_width(hint, L.w - 3))],
                              width=min(len(hint) + 4, L.w - 3)))

    draw_hint()
    while not PEND["quit"]:
        if relayout_if_resized():
            draw_hint()
        tick()
        if PEND["theme"]:
            PEND["theme"] = False
            cur = [k for k, v in THEMES.items() if v is L.theme][0]
            L.theme = THEMES[names[(names.index(cur) + 1) % len(names)]]
            paint_ui()
            draw_hint()
        if PEND["mode"]:
            PEND["mode"] = False
            nxt = MODES[(MODES.index(ACTIVE_SHOW) + 1) % len(MODES)]
            run_opener_only(nxt)
            draw_hint()
        if PEND["egg"]:
            PEND["egg"] = False
            egg()
            draw_hint()
        sleep(0.04)


def kiosk() -> None:
    """--kiosk: cycle modes, themes, and text until any keypress (for projectors/booths)."""
    global MODE, L, TAG
    MODE = "kiosk"
    theme_names = list(THEMES)
    idx = 0
    while not PEND["quit"]:
        mode_name = pick_show_mode()
        theme_name = theme_names[idx % len(theme_names)]
        text, sub = KIOSK_TEXTS[idx % len(KIOSK_TEXTS)]
        A.text = text
        A.subtitle = sub
        TAG = random.choice(TAGLINES)
        w, h = (L.w, L.h) if VIRTUAL else shutil.get_terminal_size((80, 24))
        new_l = make_layout(A, w, h, THEMES[theme_name])
        if new_l is not None:
            L = new_l
        intro(forced_mode=mode_name)
        hold_end = now() + 3.0 / SPEED
        while now() < hold_end and not PEND["quit"]:
            if relayout_if_resized():
                pass
            tick(0.22)
            sleep(0.05)
        idx += 1


# ───────────────────────── keyboard & signals ─────────────────────────
def _on_sigwinch(signum, frame):
    global RESIZED
    RESIZED = True


class Keys:
    active, fd, old = False, None, None

    def __enter__(self):
        if VIRTUAL or not (sys.stdin.isatty() and sys.stdout.isatty()):
            return self
        if termios:
            try:
                self.fd = sys.stdin.fileno()
                self.old = termios.tcgetattr(self.fd)
                tty.setcbreak(self.fd)
                self.active = True
            except Exception:
                self.fd = self.old = None
        elif msvcrt:
            self.active = True
        return self

    def read(self) -> str:
        data = ""
        if self.fd is not None:
            while select.select([self.fd], [], [], 0)[0]:
                b = os.read(self.fd, 64)
                if not b:
                    break
                data += b.decode("utf-8", "ignore")
        elif msvcrt:
            while msvcrt.kbhit():
                data += msvcrt.getwch()
        return data

    def __exit__(self, *exc):
        if self.fd is not None and self.old is not None:
            try:
                termios.tcflush(self.fd, termios.TCIFLUSH)
                termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)
            except Exception:
                pass
        elif msvcrt and self.active:
            while msvcrt.kbhit():
                msvcrt.getwch()


def poll_keys() -> None:
    global FF, TYPED
    if not (KEYS and KEYS.active):
        return
    s = KEYS.read()
    if not s:
        return
    if MODE == "quick":
        FF = True
        return
    if MODE == "kiosk":
        PEND["quit"] = True
        FF = True
        return
    if s[0] == "\x1b" and len(s) > 1:
        return
    for ch in s:
        low = ch.lower()
        if low in (" ", "g"):
            PEND["burst"] = True
        elif MODE == "intro" and (ch in ("\r", "\n", "\x1b") or low in ("s", "q")):
            FF = True
        elif MODE == "live":
            if low == "t":
                PEND["theme"] = True
            elif low == "m":
                PEND["mode"] = True
            elif low == "q" or ch == "\x1b":
                PEND["quit"] = True
            TYPED = (TYPED + low)[-8:]
            if TYPED.endswith("sudo"):
                PEND["egg"], TYPED = True, ""


# ───────────────────────── recording ─────────────────────────
class Rec:
    def __init__(self, path: str, w: int, h: int, title: str):
        self.f = open(path, "w", encoding="utf-8")
        self.t0 = now()
        hdr = {"version": 2, "width": w, "height": h, "timestamp": int(time.time()), "title": title,
               "env": {"TERM": "xterm-256color", "SHELL": "/bin/bash"}}
        self.f.write(json.dumps(hdr) + "\n")

    def write(self, s: str) -> None:
        self.f.write(json.dumps([round(now() - self.t0, 4), "o", s], ensure_ascii=False) + "\n")

    def close(self) -> None:
        self.f.close()


def export_recording(cast: str, target: str) -> None:
    ext = os.path.splitext(target)[1].lower()
    err = lambda m: print(m, file=sys.stderr)
    if ext == ".gif":
        if shutil.which("agg"):
            subprocess.run(["agg", cast, target], check=False)
            err(f"saved {target}")
        else:
            err(f"saved {cast}\n  make the GIF:  agg {cast} {target}")
    elif ext == ".svg":
        if shutil.which("svg-term"):
            subprocess.run(["svg-term", "--in", cast, "--out", target, "--window"], check=False)
            err(f"saved {target}")
        else:
            err(f"saved {cast}\n  make the SVG:  svg-term --in {cast} --out {target} --window")
    else:
        err(f"saved {cast}")


# ───────────────────────── config, env overrides & session guard ─────────────────────────
def load_config(path: str | None) -> dict:
    candidates = []
    if path:
        candidates.append(path)
    elif os.environ.get("EHB_CONFIG"):
        candidates.append(os.environ["EHB_CONFIG"])
    else:
        candidates.append(os.path.expanduser("~/.config/ehb/config.json"))
    for p in candidates:
        if p and os.path.isfile(p):
            try:
                with open(p, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
    return {}


def session_guard_check() -> bool:
    """Return True if already shown once in this session (e.g., tmux session / tty parent)."""
    if not getattr(A, "once", False) or VIRTUAL:
        return False
    key = os.environ.get("EHB_SESSION_ID") or os.environ.get("TMUX") or f"ppid_{os.getppid()}"
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in key)[:64]
    marker = os.path.join(tempfile.gettempdir(), f"ehb_once_{safe}.flag")
    if os.path.exists(marker):
        return True
    try:
        with open(marker, "w", encoding="utf-8") as fh:
            fh.write(str(int(time.time())))
    except Exception:
        pass
    return False


# ───────────────────────── main ─────────────────────────
def static_banner(width: int) -> None:
    styles = ("ascii", "mini") if ASCII_MODE else ("big", "compact", "mini")
    for style in styles:
        art = build_art(A.text, style, max(10, width - 2))
        if art:
            print("\n".join(r.rstrip() for r in art))
            break
    if A.subtitle:
        print(f"\n  [ {A.subtitle} ]")
    print(f"\n  {TAG}")


def parse_args():
    p = argparse.ArgumentParser(
        description="Glitchy, colorful 7-mode animated terminal banner.",
        epilog="--demo keys: SPACE/g = glitch burst | t = next theme | m = swap opener | q = quit")
    p.add_argument("--config", help="JSON config file (default: ~/.config/ehb/config.json)")
    p.add_argument("--preset", choices=list(PRESETS), help="preset profile: shell, workshop, stand")
    p.add_argument("--mode", help="random, single mode, or comma list (classic,breach,ransom,radar,scan,sqli,bios)")
    p.add_argument("--text", help="banner text (default: ETHICAL HACKING)")
    p.add_argument("--subtitle", help='line under the banner, e.g. "Session 03"')
    p.add_argument("--tagline", help="custom tagline (default: random)")
    p.add_argument("--boot", help='boot lines, ";"-separated')
    p.add_argument("--theme", choices=list(THEMES), help="color theme")
    p.add_argument("--quick", action="store_true", help="~1.5s classic intro, no flash/beep (for shell startup)")
    p.add_argument("--demo", "--hold", action="store_true", help="stay live after the intro")
    p.add_argument("--kiosk", action="store_true", help="cycle modes, themes and text until a keypress")
    p.add_argument("--loop", action="store_true", help="replay until Ctrl+C")
    p.add_argument("--fast", action="store_true", help="2x speed")
    p.add_argument("--compact", action="store_true", help="force the smaller banner")
    p.add_argument("--once", action="store_true", help="play only once per shell/tmux session")
    p.add_argument("--no-panels", action="store_true", help="hide the side panels")
    p.add_argument("--no-lock", action="store_true", help="hide the padlock")
    p.add_argument("--no-flash", action="store_true", help="disable all screen flashes")
    p.add_argument("--no-beep", action="store_true", help="mute terminal bell")
    p.add_argument("--ascii", action="store_true", help="ASCII-only fallback (auto on TERM=linux / NO_COLOR)")
    p.add_argument("--lowbw", action=argparse.BooleanOptionalAction, default=None,
                   help="fewer colors/updates for slow links (auto-on over SSH)")
    p.add_argument("--record", metavar="FILE", help="record to FILE (.cast, .gif, .svg); anonymizes user@host")
    p.add_argument("--size", default="100x32", help="virtual size for headless --record (default: %(default)s)")
    p.add_argument("--seed", type=int, help="random seed (repeatable recordings)")
    args = p.parse_args()

    # Merge precedence: defaults < config file < preset < EHB_* env < CLI flags
    cfg = load_config(args.config)
    preset_name = args.preset or os.environ.get("EHB_PRESET") or cfg.get("preset")
    merged = {}
    merged.update(cfg)
    if preset_name and preset_name in PRESETS:
        merged.update(PRESETS[preset_name])

    env_map = {
        "EHB_MODE": "mode", "EHB_THEME": "theme", "EHB_TEXT": "text", "EHB_SUBTITLE": "subtitle",
        "EHB_NO_FLASH": "no_flash", "EHB_NO_BEEP": "no_beep", "EHB_ASCII": "ascii", "EHB_ONCE": "once",
    }
    for env_k, field in env_map.items():
        if env_k in os.environ:
            val = os.environ[env_k]
            merged[field] = val in ("1", "true", "yes") if field in ("no_flash", "no_beep", "ascii", "once") else val

    for field, default in (
        ("mode", "random"), ("text", "ETHICAL HACKING"), ("theme", "rainbow"), ("subtitle", None),
        ("quick", False), ("demo", False), ("kiosk", False), ("once", False),
        ("no_panels", False), ("no_lock", False), ("no_flash", False), ("no_beep", False), ("ascii", False),
    ):
        cli_val = getattr(args, field)
        if cli_val is None or cli_val is False:
            setattr(args, field, merged.get(field, default))
    return args


def main() -> None:
    global A, L, REC, SCREEN, KEYS, SPEED, LEVELS, DT, TRUECOLOR, LOWBW, VIRTUAL
    global TAG, BOOT_LINES, MODE, NO_COLOR, NO_FLASH, NO_BEEP
    A = parse_args()
    if A.seed is not None:
        random.seed(A.seed)
    SPEED = 2.0 if A.fast else 1.0
    TAG = A.tagline or random.choice(TAGLINES)
    if A.boot:
        BOOT_LINES = [b.strip() for b in A.boot.split(";") if b.strip()][:6] or BOOT_DEFAULT

    is_tty = sys.stdout.isatty()
    VIRTUAL = bool(A.record) and not is_tty
    NO_COLOR = bool(os.environ.get("NO_COLOR")) and not VIRTUAL
    ascii_auto = (os.environ.get("TERM") == "linux") or NO_COLOR
    configure_glyph_mode(bool(A.ascii or ascii_auto))
    NO_FLASH = bool(A.no_flash or A.quick)
    NO_BEEP = bool(A.no_beep or A.quick)
    if A.quick:
        A.mode = "classic"

    if session_guard_check():
        return

    LOWBW = A.lowbw if A.lowbw is not None else bool(os.environ.get("SSH_CONNECTION"))
    TRUECOLOR = VIRTUAL or (not NO_COLOR and not LOWBW and (
        os.environ.get("COLORTERM", "").lower() in ("truecolor", "24bit")
        or "WT_SESSION" in os.environ or os.name == "nt"))
    if LOWBW:
        LEVELS = 16
    if os.name == "nt":
        os.system("")

    if hasattr(signal, "SIGWINCH"):
        signal.signal(signal.SIGWINCH, _on_sigwinch)

    if VIRTUAL:
        try:
            w, h = (int(x) for x in A.size.lower().split("x"))
        except ValueError:
            sys.exit("--size must look like 100x32")
    else:
        w, h = shutil.get_terminal_size((80, 24))
    L = make_layout(A, w, h, THEMES[A.theme])
    if not (is_tty or VIRTUAL) or L is None:
        if is_tty:
            out(CLEAR)
            print(f"[ terminal too small ({w}x{h}) for the animation ]\n")
        static_banner(w)
        return

    SCREEN, KEYS = Screen(), Keys()
    cast = None
    if A.record:
        cast = os.path.splitext(A.record)[0] + ".cast" if A.record.lower().endswith((".gif", ".svg")) else A.record
        REC = Rec(cast, w, h, A.text)

    try:
        with KEYS:
            out(HIDE)
            if A.kiosk and not A.quick:
                kiosk()
            else:
                while True:
                    intro()
                    if A.demo and not A.quick:
                        live()
                        break
                    if not A.loop:
                        break
                    sleep(1.5)
    except KeyboardInterrupt:
        pass
    finally:
        out(goto(min(L.end, L.h), 1) + (RESET if not NO_COLOR else "") + SHOW + "\n")
        if REC:
            REC.close()
    if REC:
        export_recording(cast, A.record)


if __name__ == "__main__":
    main()
