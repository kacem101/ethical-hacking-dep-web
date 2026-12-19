"""Accessible modal dialogs for authentication, confirmations, flags, writeups, and narrow inspection."""

from __future__ import annotations

import asyncio
from typing import Any

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Markdown, Static

from eh_tooling.tui.theme import ThemePalette, paint


class ConfirmModal(ModalScreen[bool]):
    """Destructive-action confirmation modal defaulting focus to Cancel."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
        Binding("n", "cancel", "Cancel"),
        Binding("y", "confirm", "Confirm"),
    ]

    def __init__(
        self,
        title: str,
        impact: str,
        confirm_label: str = "Confirm Stop",
        palette: ThemePalette | None = None,
    ) -> None:
        super().__init__()
        self._title = title
        self._impact = impact
        self._confirm_label = confirm_label
        self._palette = palette

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-surface-danger", id="modal-box"):
            yield Label(f"! {self._title}", classes="modal-title")
            yield Static(self._impact, id="modal-impact")
            with Horizontal(classes="modal-actions"):
                yield Button("Cancel [Esc]", id="btn-cancel")
                yield Button(self._confirm_label, classes="-danger", id="btn-confirm")

    def on_mount(self) -> None:
        # Safe option receives initial focus for destructive prompts.
        self.query_one("#btn-cancel", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "btn-confirm")

    def action_confirm(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)


class HelpModal(ModalScreen[None]):
    """Keyboard shortcut reference overlay."""

    BINDINGS = [
        Binding("escape", "close", "Close"),
        Binding("question_mark", "close", "Close"),
        Binding("q", "close", "Close"),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-surface-wide", id="modal-box"):
            yield Label("Keyboard Shortcuts & Workspace Guide", classes="modal-title")
            with VerticalScroll():
                yield Static(
                    "Views & Layout\n"
                    "  1-5         Switch Overview / Catalog / My Labs / Admin / Cluster\n"
                    "  Tab         Move focus between Navigation, Table, and Inspector\n"
                    "  j / k / ↑↓  Move selection inside focused table\n"
                    "  Enter / i   Toggle detailed Inspector overlay (ideal on narrow screens)\n"
                    "  F2          Toggle Plum Dark vs. ANSI 16-color safe theme\n\n"
                    "Catalog & Filtering\n"
                    "  /           Focus keyword search box (Esc returns to table)\n"
                    "  p           Cycle Pillar filter (All / Web / Cloud / Net)\n"
                    "  v           Cycle Progress filter (Todo / Running / Ind / Guided)\n"
                    "  w           Cycle Writeup filter (Ready / Revealed / None)\n"
                    "  t           Cycle #Tag filter across catalog tags\n"
                    "  c           Clear active search and filters\n\n"
                    "Learning & Lab Operations\n"
                    "  l           Launch selected challenge instance\n"
                    "  f           Submit EH{...} flag for selected challenge/lab\n"
                    "  o           Open/Reveal official Writeup & Study Notes\n"
                    "  G           Open Guided Mindset Coach (non-spoiler research steps)\n"
                    "  m           Mark next unread reading module complete\n"
                    "  e / x / g   Extend (+30m) / Stop (confirm) / Stream SSE logs\n\n"
                    "Account & Admin Ops\n"
                    "  a           Sign in to Range API (unlocks My Labs & personal state)\n"
                    "  s / R / T   Sync content / Reap expired labs / Toggle quick tunnel\n"
                    "  r / ? / q   Refresh data / Toggle help / Quit",
                    id="help-content",
                    markup=False,
                )
            with Horizontal(classes="modal-actions"):
                yield Button("Close [Esc]", classes="-primary", id="btn-close")

    def on_mount(self) -> None:
        self.query_one("#btn-close", Button).focus()

    def on_button_pressed(self, _: Button.Pressed) -> None:
        self.dismiss(None)

    def action_close(self) -> None:
        self.dismiss(None)


class LoginModal(ModalScreen[dict[str, Any] | None]):
    """Interactive sign-in modal updating the shared RangeApiClient token."""

    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, client: Any, palette: ThemePalette) -> None:
        super().__init__()
        self._client = client
        self._palette = palette
        self._busy = False

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-surface", id="modal-box"):
            yield Label("Sign in to Ethical Hacking Range", classes="modal-title")
            yield Static("Authenticate to manage My Labs, save module progress, and submit flags.")
            yield Input(placeholder="Username or email", id="login-user", classes="modal-input")
            yield Input(placeholder="Password", password=True, id="login-pass", classes="modal-input")
            yield Static("", id="login-status")
            with Horizontal(classes="modal-actions"):
                yield Button("Cancel [Esc]", id="btn-login-cancel")
                yield Button("Sign In [Enter]", classes="-primary", id="btn-login-submit")

    def on_mount(self) -> None:
        self.query_one("#login-user", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "login-user":
            self.query_one("#login-pass", Input).focus()
        elif event.input.id == "login-pass":
            self._submit()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-login-cancel":
            self.dismiss(None)
        elif event.button.id == "btn-login-submit":
            self._submit()

    def action_cancel(self) -> None:
        self.dismiss(None)

    def _submit(self) -> None:
        if self._busy:
            return
        user_val = self.query_one("#login-user", Input).value.strip()
        pass_val = self.query_one("#login-pass", Input).value
        status = self.query_one("#login-status", Static)
        if not user_val or not pass_val:
            status.update(paint("! Both username/email and password are required.", self._palette.warning))
            return
        self._busy = True
        status.update(paint("… Signing in…", self._palette.info))
        self.run_worker(self._do_login(user_val, pass_val), exclusive=True)

    async def _do_login(self, user_val: str, pass_val: str) -> None:
        status = self.query_one("#login-status", Static)
        try:
            auth = await asyncio.to_thread(self._client.login, user_val, pass_val)
            self.dismiss(auth)
        except Exception as exc:
            self._busy = False
            status.update(paint(f"× Sign-in failed: {exc}", self._palette.error))


class FlagSubmitModal(ModalScreen[dict[str, Any] | None]):
    """Modal for submitting a captured EH{...} flag without leaving the TUI."""

    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, client: Any, challenge_id: str, challenge_title: str, palette: ThemePalette) -> None:
        super().__init__()
        self._client = client
        self._challenge_id = challenge_id
        self._challenge_title = challenge_title
        self._palette = palette
        self._busy = False

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-surface", id="modal-box"):
            yield Label(f"Submit Flag · {self._challenge_title}", classes="modal-title")
            yield Static(f"Challenge ID: {self._challenge_id}")
            yield Input(placeholder="EH{enter_captured_flag}", id="flag-input", classes="modal-input")
            yield Static("", id="flag-status")
            with Horizontal(classes="modal-actions"):
                yield Button("Cancel [Esc]", id="btn-flag-cancel")
                yield Button("Verify Flag [Enter]", classes="-primary", id="btn-flag-submit")

    def on_mount(self) -> None:
        self.query_one("#flag-input", Input).focus()

    def on_input_submitted(self, _: Input.Submitted) -> None:
        self._submit()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-flag-cancel":
            self.dismiss(None)
        elif event.button.id == "btn-flag-submit":
            self._submit()

    def action_cancel(self) -> None:
        self.dismiss(None)

    def _submit(self) -> None:
        if self._busy:
            return
        flag_val = self.query_one("#flag-input", Input).value.strip()
        status = self.query_one("#flag-status", Static)
        if not flag_val:
            status.update(paint("! Paste a captured flag before verifying.", self._palette.warning))
            return
        self._busy = True
        status.update(paint("… Verifying flag…", self._palette.info))
        self.run_worker(self._do_submit(flag_val), exclusive=True)

    async def _do_submit(self, flag_val: str) -> None:
        status = self.query_one("#flag-status", Static)
        try:
            res = await asyncio.to_thread(self._client.submit_flag, self._challenge_id, flag_val)
            if res.get("correct"):
                self.dismiss(res)
            else:
                self._busy = False
                msg = str(res.get("message") or "Flag rejected.")
                status.update(paint(f"! {msg}", self._palette.warning))
        except Exception as exc:
            self._busy = False
            status.update(paint(f"× Submission error: {exc}", self._palette.error))


class WriteupModal(ModalScreen[bool]):
    """Writeup reader supporting pre-solve Guided Solve warning confirmation."""

    BINDINGS = [Binding("escape", "close", "Close"), Binding("q", "close", "Close")]

    def __init__(
        self,
        client: Any,
        challenge: dict[str, Any],
        palette: ThemePalette,
    ) -> None:
        super().__init__()
        self._client = client
        self._challenge = challenge
        self._palette = palette
        self._revealed_now = False
        self._needs_confirm = bool(
            challenge.get("hasWriteup", True)
            and not challenge.get("isSolved")
            and not challenge.get("writeupRevealed")
        )

    def compose(self) -> ComposeResult:
        title = str(self._challenge.get("title", self._challenge.get("id", "")))
        with Vertical(classes="modal-surface-wide", id="modal-box"):
            yield Label(f"Walkthrough · {title}", classes="modal-title")
            with VerticalScroll(id="writeup-scroll"):
                if not self._challenge.get("hasWriteup", True):
                    yield Static(
                        paint(
                            "i No official WRITEUP.md was provided for this challenge.",
                            self._palette.text_secondary,
                        ),
                        id="writeup-state",
                    )
                elif self._needs_confirm:
                    yield Static(
                        paint(
                            "! Revealing the official writeup before solving records this lab as a Guided Solve.",
                            self._palette.warning,
                        ),
                        id="writeup-state",
                    )
                else:
                    yield Static(paint("… Loading writeup…", self._palette.info), id="writeup-state")
                yield Markdown("", id="writeup-markdown")
            with Horizontal(classes="modal-actions"):
                if self._needs_confirm:
                    yield Button("Keep Trying [Esc]", id="btn-wu-close")
                    yield Button("Reveal Walkthrough", classes="-primary", id="btn-wu-reveal")
                else:
                    yield Button("Close [Esc]", classes="-primary", id="btn-wu-close")

    def on_mount(self) -> None:
        if self._needs_confirm:
            self.query_one("#btn-wu-close", Button).focus()
        else:
            self.query_one("#btn-wu-close", Button).focus()
            if self._challenge.get("hasWriteup", True):
                self.run_worker(self._load_writeup(reveal=False), exclusive=True)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-wu-reveal":
            self.query_one("#btn-wu-reveal", Button).disabled = True
            self.run_worker(self._load_writeup(reveal=True), exclusive=True)
        else:
            self.dismiss(self._revealed_now)

    def action_close(self) -> None:
        self.dismiss(self._revealed_now)

    async def _load_writeup(self, reveal: bool) -> None:
        state_lbl = self.query_one("#writeup-state", Static)
        md = self.query_one("#writeup-markdown", Markdown)
        cid = str(self._challenge["id"])
        try:
            if reveal:
                try:
                    data = await asyncio.to_thread(self._client.reveal_writeup, cid)
                except Exception:
                    data = await asyncio.to_thread(self._client.get_writeup, cid)
                self._revealed_now = True
                state_lbl.update(paint("! Walkthrough revealed (Guided mode recorded).", self._palette.warning))
            else:
                data = await asyncio.to_thread(self._client.get_writeup, cid)
                state_lbl.update(paint("✓ Official Walkthrough", self._palette.category))
            await md.update(str(data.get("markdownBody") or ""))
        except Exception as exc:
            state_lbl.update(paint(f"× Unable to load writeup: {exc}", self._palette.error))


class InspectorModal(ModalScreen[None]):
    """Responsive Inspector overlay shown via Enter/i on narrow terminals."""

    BINDINGS = [
        Binding("escape", "close", "Close"),
        Binding("i", "close", "Close"),
        Binding("q", "close", "Close"),
    ]

    def __init__(self, title: str, body_markup: str) -> None:
        super().__init__()
        self._title = title
        self._body_markup = body_markup

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-surface-wide", id="modal-box"):
            yield Label(self._title, classes="modal-title")
            with VerticalScroll():
                yield Static(self._body_markup, id="inspector-modal-body")
            with Horizontal(classes="modal-actions"):
                yield Button("Close [Esc]", classes="-primary", id="btn-ins-close")

    def on_mount(self) -> None:
        self.query_one("#btn-ins-close", Button).focus()

    def on_button_pressed(self, _: Button.Pressed) -> None:
        self.dismiss(None)

    def action_close(self) -> None:
        self.dismiss(None)


class MindsetGuideModal(ModalScreen[bool]):
    """Progressive non-spoiler Recon -> Search -> Hypothesis coaching overlay."""

    BINDINGS = [Binding("escape", "close", "Close"), Binding("q", "close", "Close")]

    def __init__(self, client: Any, challenge: dict[str, Any], palette: ThemePalette) -> None:
        super().__init__()
        self._client = client
        self._challenge = challenge
        self._palette = palette
        self._activated_now = False

    def compose(self) -> ComposeResult:
        title = str(self._challenge.get("title", self._challenge.get("id", "")))
        with Vertical(classes="modal-surface-wide", id="modal-box"):
            yield Label(f"Guided Mindset Coach · {title}", classes="modal-title")
            yield Static(paint("… Loading guided mindset state…", self._palette.info), id="guide-status")
            with VerticalScroll(id="guide-scroll"):
                yield Static("", id="guide-steps-body")
            with Horizontal(classes="modal-actions"):
                yield Button("Close [Esc]", id="btn-guide-close")
                yield Button("Enable Mindset Coach", classes="-primary", id="btn-guide-enable")
                yield Button("Next Step", classes="-primary", id="btn-guide-next")

    def on_mount(self) -> None:
        self.query_one("#btn-guide-close", Button).focus()
        self.query_one("#btn-guide-enable", Button).display = False
        self.query_one("#btn-guide-next", Button).display = False
        self.run_worker(self._load_state(), exclusive=True)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-guide-enable":
            self.run_worker(self._enable_guide(), exclusive=True)
        elif event.button.id == "btn-guide-next":
            self.run_worker(self._next_step(), exclusive=True)
        else:
            self.dismiss(self._activated_now)

    def action_close(self) -> None:
        self.dismiss(self._activated_now)

    async def _load_state(self) -> None:
        cid = str(self._challenge["id"])
        try:
            detail = await asyncio.to_thread(self._client.get_challenge, cid)
            guide = detail.get("mindsetGuide") or {}
            self._render_guide(guide, bool(detail.get("isSolved")))
        except Exception as exc:
            self.query_one("#guide-status", Static).update(
                paint(f"× Unable to load Guided Mindset state: {exc}", self._palette.error)
            )

    async def _enable_guide(self) -> None:
        cid = str(self._challenge["id"])
        try:
            guide = await asyncio.to_thread(self._client.enable_mindset_guide, cid)
            self._activated_now = True
            self._render_guide(guide, bool(self._challenge.get("isSolved")))
        except Exception as exc:
            self.query_one("#guide-status", Static).update(
                paint(f"× Sign in [a] required or guide failed: {exc}", self._palette.error)
            )

    async def _next_step(self) -> None:
        cid = str(self._challenge["id"])
        try:
            guide = await asyncio.to_thread(self._client.next_mindset_step, cid)
            self._render_guide(guide, bool(self._challenge.get("isSolved")))
        except Exception as exc:
            self.query_one("#guide-status", Static).update(
                paint(f"× Unable to unlock next step: {exc}", self._palette.error)
            )

    def _render_guide(self, guide: dict[str, Any], is_solved: bool) -> None:
        p = self._palette
        active = bool(guide.get("mindsetModeActive"))
        unlocked = int(guide.get("unlockedCount") or 0)
        total = int(guide.get("totalCount") or 0)
        steps = list(guide.get("steps") or [])

        status = self.query_one("#guide-status", Static)
        body = self.query_one("#guide-steps-body", Static)
        enable_btn = self.query_one("#btn-guide-enable", Button)
        next_btn = self.query_one("#btn-guide-next", Button)

        if total == 0:
            status.update(paint("i No guided reasoning steps authored for this challenge yet.", p.text_secondary))
            body.update("")
            enable_btn.display = False
            next_btn.display = False
            return

        if not active and not is_solved:
            status.update(
                paint(
                    f"! Blackbox mode active ({total} coaching phases available). Enabling marks solves as Guided.",
                    p.warning,
                )
            )
            enable_btn.display = True
            next_btn.display = False
        else:
            status.update(
                paint(f"✓ Mindset Coaching · {unlocked}/{total} phases unlocked", p.info, bold=True)
            )
            enable_btn.display = False
            next_btn.display = (not is_solved) and (unlocked < total)

        lines: list[str] = []
        for idx, step in enumerate(steps, start=1):
            phase = str(step.get("phase", "recon")).upper()
            stitle = str(step.get("title", ""))
            is_open = bool(step.get("unlocked"))
            badge = paint(f"[{idx}. {phase}]", p.info if is_open else p.text_muted, bold=is_open)
            lines.append(f"{badge}  {paint(stitle, p.text_primary if is_open else p.text_muted, bold=is_open)}")
            if is_open:
                prompt = str(step.get("prompt") or "").strip()
                keywords = list(step.get("searchKeywords") or [])
                checkpoint = str(step.get("checkpointQuestion") or "").strip()
                if prompt:
                    lines.append(f"    {paint(prompt, p.text_secondary)}")
                if keywords:
                    kw_line = ", ".join(str(k) for k in keywords)
                    lines.append(f"    {paint('Search:', p.warning, bold=True)} {paint(kw_line, p.category)}")
                if checkpoint:
                    lines.append(f"    {paint('Check:', p.selection, bold=True)} {paint(checkpoint, p.text_secondary)}")
            else:
                lines.append(f"    {paint('· Locked — unlock only when stuck.', p.text_muted)}")
            lines.append("")

        body.update("\n".join(lines).rstrip())
