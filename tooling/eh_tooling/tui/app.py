"""Interactive Textual workbench (ehtui) for Ethical Hacking Range learners & admins."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import ContentSwitcher, DataTable, Input, RichLog, Static

from eh_tooling.client import ApiError, RangeApiClient, default_api_url
from eh_tooling.tui.modals import (
    ConfirmModal,
    FlagSubmitModal,
    HelpModal,
    InspectorModal,
    LoginModal,
    MindsetGuideModal,
    WriteupModal,
)
from eh_tooling.tui.renderers import (
    NAV_ITEMS,
    render_activity_line,
    render_challenge_inspector,
    render_filter_chips,
    render_footer_shortcuts,
    render_header_lines,
    render_instance_inspector,
    render_nav_strip,
    render_sidebar_health,
    render_tunnel_card,
)
from eh_tooling.tui.state import (
    MIN_COLS,
    MIN_ROWS,
    PILLAR_OPTIONS,
    STATUS_OPTIONS,
    WRITEUP_OPTIONS,
    FeedbackLevel,
    OperationFeedback,
    TuiState,
    ViewId,
    breakpoint_for_size,
    cycle_option,
    filter_challenges_local,
    format_ttl_remaining,
    now_hms,
)
from eh_tooling.tui.theme import (
    PLUM_DARK,
    ThemePalette,
    active_palette,
    build_css,
    difficulty_label,
    driver_label,
    paint,
    solve_status_label,
    status_token,
    truncate_text,
    writeup_status_label,
)


class EthicalHackingTui(App[None]):
    """Semantic, responsive Textual TUI separating layout, state, theme, and API logic."""

    CSS = build_css(PLUM_DARK)

    BINDINGS = [
        Binding("1", "switch_view('overview')", "Overview"),
        Binding("2", "switch_view('catalog')", "Catalog"),
        Binding("3", "switch_view('labs')", "My Labs"),
        Binding("4", "switch_view('admin')", "Admin Ops"),
        Binding("5", "switch_view('cluster')", "Cluster"),
        Binding("j", "cursor_down", "Down", show=False),
        Binding("k", "cursor_up", "Up", show=False),
        Binding("slash", "focus_filter", "Search"),
        Binding("escape", "handle_escape", "Back", show=False),
        Binding("p", "cycle_pillar", "Pillar", show=False),
        Binding("v", "cycle_status", "Status", show=False),
        Binding("w", "cycle_writeup", "Writeup", show=False),
        Binding("t", "cycle_tag", "Tag", show=False),
        Binding("c", "clear_filters", "Clear", show=False),
        Binding("i", "open_inspector_modal", "Inspect", show=False),
        Binding("enter", "open_inspector_modal", "Inspect", show=False),
        Binding("l", "launch_selected", "Launch"),
        Binding("f", "submit_flag", "Flag"),
        Binding("o", "open_writeup", "Writeup"),
        Binding("G", "open_mindset_guide", "Guide"),
        Binding("m", "complete_next_doc", "Mark Doc", show=False),
        Binding("e", "extend_selected", "Extend"),
        Binding("x", "stop_selected", "Stop"),
        Binding("g", "stream_logs", "Logs"),
        Binding("s", "sync_repo", "Sync", show=False),
        Binding("R", "reap_expired", "Reap", show=False),
        Binding("T", "toggle_tunnel", "Tunnel", show=False),
        Binding("a", "open_login", "Sign In"),
        Binding("r", "refresh_all", "Refresh"),
        Binding("f2", "toggle_theme", "Theme", show=False),
        Binding("question_mark", "open_help", "Help"),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(
        self,
        api_url: str | None = None,
        token: str | None = None,
        client: RangeApiClient | None = None,
    ) -> None:
        super().__init__()
        self.client = client or RangeApiClient(base_url=api_url or default_api_url(), token=token)
        self.state = TuiState()
        self._topic_cache: dict[str, dict[str, Any]] = {}
        self._catalog_rows: list[dict[str, Any]] = []

    @property
    def palette(self) -> ThemePalette:
        return active_palette(self.state.use_ansi_theme)

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if getattr(self.screen, "is_modal", False):
            return False
        if isinstance(self.focused, Input):
            return action == "handle_escape"
        return True

    def compose(self) -> ComposeResult:
        with Vertical(id="header-bar"):
            yield Static("", id="header-top")
            yield Static("", id="header-sub")

        with Vertical(id="nav-top"):
            yield Static("", id="nav-strip")

        with Horizontal(id="workspace-body"):
            with Vertical(id="sidebar"):
                yield Static("WORKSPACE", classes="sidebar-heading")
                for vid, key, label in NAV_ITEMS:
                    yield Static(f"[{key}] {label}", id=f"nav-{vid}", classes="nav-item")
                yield Static("INFRA HEALTH", classes="sidebar-health-heading")
                yield Static("", id="sidebar-health")

            with Vertical(id="main-column"):
                with ContentSwitcher(initial="overview", id="view-switcher"):
                    with Vertical(id="overview"):
                        with Horizontal(id="overview-summary"):
                            yield Static("", id="metric-modules", classes="metric-card")
                            yield Static("", id="metric-solves", classes="metric-card")
                            yield Static("", id="metric-labs", classes="metric-card")
                            yield Static("", id="metric-infra", classes="metric-card")
                        yield DataTable(id="overview-topics-table", cursor_type="row")

                    with Vertical(id="catalog"):
                        with Vertical(id="filter-bar"):
                            with Horizontal(id="filter-row"):
                                yield Input(
                                    placeholder="Search keyword, topic, or #tag (/ to focus, Esc returns)…",
                                    id="filter-input",
                                )
                            yield Static("", id="filter-chips")
                        yield DataTable(id="catalog-table", cursor_type="row")

                    with Vertical(id="labs"):
                        yield Static("", id="labs-empty", classes="panel-card")
                        yield DataTable(id="my-labs-table", cursor_type="row")
                        yield RichLog(id="log-drawer", highlight=False, markup=False)

                    with Vertical(id="admin"):
                        yield Static("", id="admin-notice", classes="panel-card")
                        yield DataTable(id="admin-instances-table", cursor_type="row")

                    with Vertical(id="cluster"):
                        yield Static("", id="tunnel-status", classes="panel-card")
                        yield DataTable(id="k3s-table", cursor_type="row")

            with Vertical(id="inspector-pane"):
                yield Static("", id="inspector-body")

        with Vertical(id="too-small-overlay"):
            yield Static("", id="too-small-box")

        with Vertical(id="bottom-chrome"):
            yield Static("", id="activity-bar")
            yield Static("", id="footer-bar")

    def on_mount(self) -> None:
        ot = self.query_one("#overview-topics-table", DataTable)
        ot.add_columns("#", "Topic", "Pillar", "Modules", "Labs", "Writeups", "State")

        ct = self.query_one("#catalog-table", DataTable)
        ct.add_columns("Title", "Status", "Pillar", "Diff", "Driver", "Writeup", "Pts")

        mt = self.query_one("#my-labs-table", DataTable)
        mt.add_columns("ShortID", "Challenge", "Driver", "Status", "TTL", "Target URL")

        at = self.query_one("#admin-instances-table", DataTable)
        at.add_columns("ShortID", "User", "Challenge", "Driver", "Status", "Expires")

        kt = self.query_one("#k3s-table", DataTable)
        kt.add_columns("Namespace", "Pod", "Ready", "Status")

        self.set_interval(1.0, self._tick_timers)
        self._apply_layout_breakpoint(self.size.width, self.size.height)
        self._render_all_chrome()
        self.call_later(self.action_refresh_all)

    def on_resize(self, event: Any) -> None:
        self._apply_layout_breakpoint(event.size.width, event.size.height)

    def _apply_layout_breakpoint(self, width: int, height: int) -> None:
        mode = breakpoint_for_size(width, height)
        self.state.layout_mode = mode
        too_small = mode == "too_small"

        self.query_one("#workspace-body").display = not too_small
        self.query_one("#header-bar").display = not too_small
        self.query_one("#activity-bar").display = not too_small
        self.query_one("#footer-bar").display = not too_small
        self.query_one("#too-small-overlay").display = too_small

        if too_small:
            self.query_one("#nav-top").display = False
            self.query_one("#too-small-box", Static).update(
                paint(
                    f"! Terminal size ({width}x{height}) is below minimum {MIN_COLS}x{MIN_ROWS}.\n\n"
                    "Resize your terminal window larger to restore workspace panels.",
                    self.palette.warning,
                )
            )
            return

        self.query_one("#sidebar").display = mode == "wide"
        self.query_one("#nav-top").display = mode in ("medium", "narrow")
        self.query_one("#inspector-pane").display = mode in ("wide", "medium")
        self._render_header_and_footer()

    def _set_feedback(self, level: FeedbackLevel, message: str) -> None:
        self.state.feedback = OperationFeedback(level=level, message=message, timestamp=now_hms())
        self.query_one("#activity-bar", Static).update(render_activity_line(self.state, self.palette))

    def _render_header_and_footer(self) -> None:
        p = self.palette
        top, sub = render_header_lines(self.state, p, max(60, self.size.width))
        self.query_one("#header-top", Static).update(top)
        self.query_one("#header-sub", Static).update(sub)
        self.query_one("#nav-strip", Static).update(render_nav_strip(self.state, p))
        self.query_one("#footer-bar", Static).update(
            render_footer_shortcuts(self.state.active_view, self.state.layout_mode == "narrow", p)
        )
        self.query_one("#activity-bar", Static).update(render_activity_line(self.state, p))

    def _render_sidebar(self) -> None:
        p = self.palette
        for vid, key, label in NAV_ITEMS:
            widget = self.query_one(f"#nav-{vid}", Static)
            active = self.state.active_view == vid
            suffix = f" ({self.state.active_labs_count})" if vid == "labs" and self.state.active_labs_count > 0 else ""
            prefix = ">" if active else " "
            widget.update(
                paint(
                    f"{prefix} [{key}] {label}{suffix}",
                    p.selection if active else p.text_secondary,
                    bold=active,
                )
            )
            widget.set_class(active, "-active")
        self.query_one("#sidebar-health", Static).update("\n".join(render_sidebar_health(self.state, p)))

    def _render_overview_view(self) -> None:
        p = self.palette
        docs_done = sum(int(t.get("docsCompleted", 0)) for t in self.state.topics)
        docs_total = sum(int(t.get("docsCount", 0)) for t in self.state.topics)
        indep = sum(1 for c in self.state.challenges if c.get("isSolved") and not c.get("isGuidedSolve"))
        guided = sum(1 for c in self.state.challenges if c.get("isSolved") and c.get("isGuidedSolve"))
        total_c = len(self.state.challenges)

        self.query_one("#metric-modules", Static).update(
            f"{paint('MODULES READ', p.text_muted, bold=True)}\n"
            f"{paint(f'i {docs_done}/{docs_total}', p.info, bold=True)}\n"
            f"{paint('Reading packs', p.text_muted)}"
        )
        self.query_one("#metric-solves", Static).update(
            f"{paint('LABS SOLVED', p.text_muted, bold=True)}\n"
            f"{paint(f'✓ {indep} ind', p.success, bold=True)}  {paint(f'! {guided} g', p.warning, bold=True)}\n"
            f"{paint(f'of {total_c} challenges', p.text_muted)}"
        )
        labs_col = p.selection if self.state.active_labs_count > 0 else p.text_secondary
        labs_sym = "●" if self.state.active_labs_count > 0 else "·"
        self.query_one("#metric-labs", Static).update(
            f"{paint('MY RUNNING LABS', p.text_muted, bold=True)}\n"
            f"{paint(f'{labs_sym} {self.state.active_labs_count}/{self.state.max_labs_per_user}', labs_col, bold=True)}\n"
            f"{paint('[3] My Labs view', p.text_muted)}"
        )
        infra_ok = bool(self.state.challenges or self.state.admin_health)
        infra_txt = (
            status_token("✓", "ONLINE", "success", p)
            if infra_ok
            else status_token("×", "OFFLINE", "error", p)
        )
        self.query_one("#metric-infra", Static).update(
            f"{paint('CONTROL PLANE', p.text_muted, bold=True)}\n"
            f"{infra_txt}\n"
            f"{paint('Press [r] refresh', p.text_muted)}"
        )

        ot = self.query_one("#overview-topics-table", DataTable)
        ot.clear()
        for t in self.state.topics:
            dc = int(t.get("docsCompleted", 0))
            dt = int(t.get("docsCount", 0))
            cs = int(t.get("challengesSolved", 0))
            ct = int(t.get("challengesCount", 0))
            wu = int(t.get("challengesWithWriteupCount", ct))
            live = int(t.get("activeInstancesCount", 0))
            mods_cell = paint(f"{dc}/{dt}", p.info, bold=(dt > 0 and dc == dt))
            labs_cell = paint(f"{cs}/{ct}", p.success, bold=(ct > 0 and cs == ct)) if ct > 0 else paint("Docs", p.text_muted)
            wu_cell = paint(f"{wu}/{ct}", p.category) if ct > 0 else paint("-", p.text_muted)
            if live > 0:
                state_cell = status_token("●", f"{live} LIVE", "selection", p)
            elif (dt + ct) > 0 and dc == dt and cs == ct:
                state_cell = status_token("✓", "DONE", "success", p)
            elif dc > 0 or cs > 0:
                state_cell = status_token("…", "ACTIVE", "info", p)
            else:
                state_cell = status_token("·", "TODO", "muted", p, bold=False)

            ot.add_row(
                f"{int(t.get('order', 0)):02d}",
                truncate_text(str(t.get("title", t.get("id", ""))), 30),
                str(t.get("pillar", "")).upper(),
                mods_cell,
                labs_cell,
                wu_cell,
                state_cell,
                key=str(t.get("id")),
            )

    def _render_catalog_view(self) -> None:
        p = self.palette
        self.query_one("#filter-chips", Static).update(render_filter_chips(self.state, p))
        ct = self.query_one("#catalog-table", DataTable)
        ct.clear()
        self._catalog_rows = filter_challenges_local(self.state.challenges, self.state.filters)
        for c in self._catalog_rows:
            ct.add_row(
                truncate_text(str(c.get("title", c.get("id", ""))), 28),
                solve_status_label(c, p),
                str(c.get("pillar", "")).upper(),
                difficulty_label(str(c.get("difficulty", "easy")), p),
                driver_label(str(c.get("driver", "docker")), p),
                writeup_status_label(c, p),
                str(c.get("points", 0)),
                key=str(c.get("id")),
            )
        if self._catalog_rows and not self.state.selected_challenge_id:
            self.state.selected_challenge_id = str(self._catalog_rows[0]["id"])

    def _render_my_labs_view(self) -> None:
        p = self.palette
        empty_box = self.query_one("#labs-empty", Static)
        mt = self.query_one("#my-labs-table", DataTable)
        if not self.state.user:
            mt.display = False
            empty_box.display = True
            empty_box.update(
                f"{status_token('i', 'Sign in required', 'info', p)}\n\n"
                "Press [a] to sign in and manage your running Docker / K3s lab instances."
            )
            return

        if not self.state.my_instances:
            mt.display = False
            empty_box.display = True
            hint_msg = paint("Open [2 Catalog] and press [l] on a challenge to start one.", p.text_muted)
            empty_box.update(
                f"{paint(f'No running lab instances (0/{self.state.max_labs_per_user} slots used).', p.text_secondary)}\n\n"
                f"{hint_msg}"
            )
            return

        empty_box.display = False
        mt.display = True
        mt.clear()
        now = datetime.now(timezone.utc)
        for i in self.state.my_instances:
            ttl_txt, soon, expired = format_ttl_remaining(str(i.get("expiresAtUtc", "")), now)
            ttl_cell = paint(ttl_txt, p.error if expired else p.warning if soon else p.info, bold=soon or expired)
            mt.add_row(
                paint(str(i.get("shortId", "")), p.selection, bold=True),
                truncate_text(str(i.get("challengeTitle") or i.get("challengeId", "")), 18),
                driver_label(str(i.get("driver", "docker")), p),
                status_token("●", str(i.get("status", "running")).upper(), "selection", p),
                ttl_cell,
                truncate_text(str(i.get("accessUrl", "")), 20),
                key=str(i.get("id")),
            )

    def _render_admin_and_cluster_views(self) -> None:
        p = self.palette
        notice = self.query_one("#admin-notice", Static)
        at = self.query_one("#admin-instances-table", DataTable)
        if not self.state.admin_health:
            at.display = False
            notice.update(
                f"{status_token('!', 'Admin session required', 'warning', p)}\n\n"
                "Press [a] to sign in with an Admin account for cluster-wide labs, Sync [s], and Reap [R].\n"
                "Regular learners can launch and manage personal labs from [2 Catalog] and [3 My Labs]."
            )
        else:
            at.display = True
            h = self.state.admin_health
            notice.update(
                f"{status_token('✓', 'Admin Connected', 'success', p)}  "
                f"Active Cluster Labs: {h.get('activeInstances', 0)}/{h.get('maxTotalActiveLabs', 25)}  ·  "
                "[s] Sync Content   [R] Reap Expired"
            )
            at.clear()
            for i in self.state.admin_instances:
                at.add_row(
                    str(i.get("shortId", "")),
                    str(i.get("username", "")),
                    truncate_text(str(i.get("challengeId", "")), 22),
                    driver_label(str(i.get("driver", "")), p),
                    status_token("●", str(i.get("status", "")).upper(), "selection", p),
                    str(i.get("expiresAtUtc", ""))[:19],
                    key=str(i.get("id")),
                )

        self.query_one("#tunnel-status", Static).update(render_tunnel_card(self.state, p))
        kt = self.query_one("#k3s-table", DataTable)
        kt.clear()
        for ns, pod, ready, st in self.state.k3s_pods:
            kt.add_row(ns, pod, ready, st)

    def _build_inspector_content(self) -> tuple[str, str]:
        p = self.palette
        view = self.state.active_view
        if view == "labs":
            inst = next(
                (i for i in self.state.my_instances if str(i.get("id")) == str(self.state.selected_instance_id)),
                self.state.my_instances[0] if self.state.my_instances else None,
            )
            return render_instance_inspector(inst, p, is_admin_row=False)
        if view == "admin":
            inst = next(
                (i for i in self.state.admin_instances if str(i.get("id")) == str(self.state.selected_instance_id)),
                self.state.admin_instances[0] if self.state.admin_instances else None,
            )
            return render_instance_inspector(inst, p, is_admin_row=True)

        chal = next(
            (c for c in self.state.challenges if str(c.get("id")) == str(self.state.selected_challenge_id)),
            self._catalog_rows[0] if self._catalog_rows else (self.state.challenges[0] if self.state.challenges else None),
        )
        topic_detail = self._topic_cache.get(str(chal.get("topicId", ""))) if chal else None
        return render_challenge_inspector(chal, topic_detail, p)

    def _render_inspector(self) -> None:
        _, body = self._build_inspector_content()
        self.query_one("#inspector-body", Static).update(body)

    def _render_all_chrome(self) -> None:
        self._render_header_and_footer()
        self._render_sidebar()
        self._render_overview_view()
        self._render_catalog_view()
        self._render_my_labs_view()
        self._render_admin_and_cluster_views()
        self._render_inspector()

    def _tick_timers(self) -> None:
        if self.state.my_instances and self.state.layout_mode != "too_small":
            self._render_my_labs_view()
            if self.state.active_view in ("catalog", "labs"):
                self._render_inspector()

    def _active_table(self) -> DataTable | None:
        mapping = {
            "overview": "#overview-topics-table",
            "catalog": "#catalog-table",
            "labs": "#my-labs-table",
            "admin": "#admin-instances-table",
            "cluster": "#k3s-table",
        }
        tid = mapping.get(self.state.active_view)
        if not tid:
            return None
        tbl = self.query_one(tid, DataTable)
        return tbl if tbl.display else None

    def _selected_challenge(self) -> dict[str, Any] | None:
        if self.state.selected_challenge_id:
            match = next((c for c in self.state.challenges if str(c["id"]) == self.state.selected_challenge_id), None)
            if match:
                return match
        return self._catalog_rows[0] if self._catalog_rows else (self.state.challenges[0] if self.state.challenges else None)

    def _selected_instance(self) -> dict[str, Any] | None:
        pool = self.state.admin_instances if self.state.active_view == "admin" else self.state.my_instances
        if self.state.selected_instance_id:
            match = next((i for i in pool if str(i["id"]) == self.state.selected_instance_id), None)
            if match:
                return match
        if pool:
            return pool[0]
        chal = self._selected_challenge()
        return chal.get("activeInstance") if chal else None

    # --- Actions & Keybindings ---

    def action_switch_view(self, view_id: ViewId) -> None:
        self.state.active_view = view_id
        self.query_one("#view-switcher", ContentSwitcher).current = view_id
        self._render_header_and_footer()
        self._render_sidebar()
        self._render_inspector()
        tbl = self._active_table()
        if tbl:
            tbl.focus()

    def action_cursor_down(self) -> None:
        tbl = self._active_table()
        if tbl:
            tbl.action_cursor_down()

    def action_cursor_up(self) -> None:
        tbl = self._active_table()
        if tbl:
            tbl.action_cursor_up()

    def action_focus_filter(self) -> None:
        self.action_switch_view("catalog")
        self.query_one("#filter-input", Input).focus()

    def action_handle_escape(self) -> None:
        if isinstance(self.focused, Input):
            self.query_one("#catalog-table", DataTable).focus()

    def action_cycle_pillar(self) -> None:
        self.state.filters.pillar = cycle_option(PILLAR_OPTIONS, self.state.filters.pillar)
        self.action_switch_view("catalog")
        self._render_catalog_view()
        self._render_inspector()

    def action_cycle_status(self) -> None:
        self.state.filters.status = cycle_option(STATUS_OPTIONS, self.state.filters.status)
        self.action_switch_view("catalog")
        self._render_catalog_view()
        self._render_inspector()

    def action_cycle_writeup(self) -> None:
        self.state.filters.writeup = cycle_option(WRITEUP_OPTIONS, self.state.filters.writeup)
        self.action_switch_view("catalog")
        self._render_catalog_view()
        self._render_inspector()

    def action_cycle_tag(self) -> None:
        tag_names = ["all"] + [
            str(t.get("tag", ""))
            for t in self.state.available_tags
            if t.get("tag")
        ]
        if len(tag_names) == 1:
            seen: list[str] = []
            for c in self.state.challenges:
                for tag in c.get("tags", []):
                    if tag not in seen:
                        seen.append(str(tag))
            tag_names.extend(seen)
        self.state.filters.tag = cycle_option(tag_names, self.state.filters.tag)
        self.action_switch_view("catalog")
        self._render_catalog_view()
        self._render_inspector()

    def action_clear_filters(self) -> None:
        self.state.filters.clear()
        self.query_one("#filter-input", Input).value = ""
        self._render_catalog_view()
        self._render_inspector()
        self._set_feedback("idle", "Cleared catalog filters.")

    def action_toggle_theme(self) -> None:
        self.state.use_ansi_theme = not self.state.use_ansi_theme
        self.screen.set_class(self.state.use_ansi_theme, "-ansi")
        self._render_all_chrome()
        mode_name = "ANSI 16-color safe" if self.state.use_ansi_theme else "Plum Dark semantic"
        self._set_feedback("info" if self.state.use_ansi_theme else "idle", f"Theme switched to {mode_name}.")

    def action_open_help(self) -> None:
        self.push_screen(HelpModal())

    def action_open_inspector_modal(self) -> None:
        title, body = self._build_inspector_content()
        self.push_screen(InspectorModal(title, body))

    def action_open_login(self) -> None:
        def on_done(auth: dict[str, Any] | None) -> None:
            if auth and auth.get("user"):
                self.state.user = auth["user"]
                self._set_feedback("success", f"Signed in as {auth['user'].get('username')}.")
                self.action_refresh_all()

        self.push_screen(LoginModal(self.client, self.palette), on_done)

    def action_refresh_all(self) -> None:
        self._set_feedback("running", "Refreshing range catalog & telemetry…")
        self.run_worker(self._refresh_worker(), exclusive=True)

    def action_launch_selected(self) -> None:
        chal = self._selected_challenge()
        if not chal:
            self._set_feedback("warning", "Select a challenge in Catalog first.")
            return
        cid = str(chal["id"])
        self._set_feedback("running", f"Provisioning {cid} ({chal.get('driver', 'docker')})…")
        self.run_worker(self._run_launch(cid), exclusive=False)

    def action_submit_flag(self) -> None:
        chal = self._selected_challenge()
        inst = self._selected_instance()
        cid = str(inst["challengeId"]) if (self.state.active_view == "labs" and inst) else (str(chal["id"]) if chal else "")
        if not cid:
            self._set_feedback("warning", "Select a challenge or running lab first.")
            return
        title = str((chal or {}).get("title") or (inst or {}).get("challengeTitle") or cid)

        def on_done(res: dict[str, Any] | None) -> None:
            if res and res.get("correct"):
                pts = res.get("pointsAwarded", 0)
                mode = "Guided" if res.get("isGuided") else "Independent"
                self._set_feedback("success", f"Flag accepted for {cid} (+{pts} pts · {mode})!")
                self.action_refresh_all()

        self.push_screen(FlagSubmitModal(self.client, cid, title, self.palette), on_done)

    def action_open_writeup(self) -> None:
        chal = self._selected_challenge()
        if not chal:
            self._set_feedback("warning", "Select a challenge first.")
            return

        def on_done(revealed: bool | None) -> None:
            if revealed:
                self._set_feedback("warning", f"Revealed walkthrough for {chal['id']} (Guided mode).")
                self.action_refresh_all()

        self.push_screen(WriteupModal(self.client, chal, self.palette), on_done)

    def action_open_mindset_guide(self) -> None:
        chal = self._selected_challenge()
        if not chal:
            self._set_feedback("warning", "Select a challenge first.")
            return

        def on_done(activated: bool | None) -> None:
            if activated:
                self._set_feedback("info", f"Guided Mindset Coach active for {chal['id']}.")
                self.action_refresh_all()

        self.push_screen(MindsetGuideModal(self.client, chal, self.palette), on_done)

    def action_complete_next_doc(self) -> None:
        chal = self._selected_challenge()
        if not chal:
            return
        topic_id = str(chal.get("topicId", ""))
        detail = self._topic_cache.get(topic_id)
        if not detail:
            self._set_feedback("warning", "Topic modules still loading; try again in a moment.")
            return
        next_doc = next((d for d in detail.get("docs", []) if not d.get("completed")), None)
        if not next_doc:
            self._set_feedback("success", f"All reading modules in '{topic_id}' are already complete.")
            return
        self._set_feedback("running", f"Marking module '{next_doc['slug']}' complete…")
        self.run_worker(self._run_complete_doc(topic_id, str(next_doc["slug"])), exclusive=False)

    def action_extend_selected(self) -> None:
        inst = self._selected_instance()
        if not inst:
            self._set_feedback("warning", "No running instance selected to extend.")
            return
        inst_id = str(inst["id"])
        self._set_feedback("running", f"Extending {inst.get('shortId', inst_id)} by +30m…")
        self.run_worker(self._run_extend(inst_id), exclusive=False)

    def action_stop_selected(self) -> None:
        inst = self._selected_instance()
        if not inst:
            self._set_feedback("warning", "No running instance selected to stop.")
            return
        inst_id = str(inst["id"])
        short_id = str(inst.get("shortId", inst_id))
        chal_id = str(inst.get("challengeId", ""))

        def on_confirm(confirmed: bool | None) -> None:
            if not confirmed:
                self._set_feedback("cancelled", f"Kept instance {short_id} running.")
                return
            self._set_feedback("running", f"Stopping instance {short_id}…")
            self.run_worker(self._run_stop(inst_id, short_id), exclusive=False)

        self.push_screen(
            ConfirmModal(
                title=f"Stop lab instance {short_id}?",
                impact=f"Destroys container/namespace for '{chal_id}' and invalidates its dynamic flag.",
                confirm_label="Stop & Clean",
                palette=self.palette,
            ),
            on_confirm,
        )

    def action_stream_logs(self) -> None:
        inst = self._selected_instance()
        if not inst:
            self._set_feedback("warning", "Select a running instance in My Labs first.")
            return
        self.action_switch_view("labs")
        inst_id = str(inst["id"])
        drawer = self.query_one("#log-drawer", RichLog)
        drawer.clear()
        drawer.write(f"Streaming SSE logs for {inst.get('shortId', inst_id)}...")
        self._set_feedback("running", f"Streaming live logs for {inst.get('shortId', inst_id)}…")
        self.run_worker(self._tail_logs(inst_id), exclusive=True)

    def action_sync_repo(self) -> None:
        self._set_feedback("running", "Syncing content/ topics and challenges into PostgreSQL…")
        self.run_worker(self._run_sync(), exclusive=False)

    def action_reap_expired(self) -> None:
        self._set_feedback("running", "Reaping expired labs & reconciling Caddy routes…")
        self.run_worker(self._run_reap(), exclusive=False)

    def action_toggle_tunnel(self) -> None:
        if not self.state.admin_health:
            self._set_feedback("warning", "Admin sign-in [a] required to toggle tunnel.")
            return
        tun = self.state.admin_health.get("tunnel") or {}
        enable = not bool(tun.get("isRunning"))
        self._set_feedback("running", f"{'Starting' if enable else 'Stopping'} Cloudflare Quick Tunnel…")
        self.run_worker(self._run_toggle_tunnel(enable), exclusive=False)

    # --- Widget Events ---

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "filter-input":
            self.state.filters.query = event.value
            self._render_catalog_view()
            self._render_inspector()

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if not event.row_key:
            return
        key = str(event.row_key.value)
        tid = event.data_table.id
        if tid == "catalog-table":
            self.state.selected_challenge_id = key
            chal = self._selected_challenge()
            if chal:
                topic_id = str(chal.get("topicId", ""))
                if topic_id and topic_id not in self._topic_cache:
                    self.run_worker(self._load_topic_detail(topic_id), exclusive=False)
            self._render_inspector()
        elif tid in ("my-labs-table", "admin-instances-table"):
            self.state.selected_instance_id = key
            self._render_inspector()
        elif tid == "overview-topics-table":
            first_chal = next((c for c in self.state.challenges if str(c.get("topicId")) == key), None)
            if first_chal:
                self.state.selected_challenge_id = str(first_chal["id"])
                if key not in self._topic_cache:
                    self.run_worker(self._load_topic_detail(key), exclusive=False)
            self._render_inspector()

    # --- Background Async Workers ---

    async def _refresh_worker(self) -> None:
        search_fn = getattr(self.client, "search_catalog", None)
        try:
            if search_fn is not None:
                data = await asyncio.to_thread(search_fn)
                self.state.topics = list(data.get("topics", []))
                self.state.docs = list(data.get("docs", []))
                self.state.challenges = list(data.get("challenges", []))
                self.state.available_tags = list(data.get("availableTags", []))
            else:
                self.state.challenges = await asyncio.to_thread(self.client.list_challenges)
                list_topics = getattr(self.client, "list_topics", None)
                if list_topics:
                    self.state.topics = await asyncio.to_thread(list_topics)
        except Exception as exc:
            self._set_feedback("error", f"API unreachable: {exc}")
            self._render_all_chrome()
            return

        if getattr(self.client, "token", None):
            me_fn = getattr(self.client, "me", None)
            if me_fn:
                try:
                    self.state.user = await asyncio.to_thread(me_fn)
                except Exception:
                    self.state.user = None

        my_inst_fn = getattr(self.client, "list_my_instances", None)
        if my_inst_fn and (self.state.user or getattr(self.client, "token", None)):
            try:
                res = await asyncio.to_thread(my_inst_fn)
                self.state.my_instances = list(res.get("instances", []))
                self.state.active_labs_count = int(res.get("activeCount", len(self.state.my_instances)))
                self.state.max_labs_per_user = int(res.get("maxActiveInstancesPerUser", 2))
            except Exception:
                self.state.my_instances = []
                self.state.active_labs_count = 0

        try:
            self.state.admin_health = await asyncio.to_thread(self.client.admin_health)
            self.state.admin_instances = await asyncio.to_thread(self.client.admin_instances)
        except ApiError:
            self.state.admin_health = None
            self.state.admin_instances = []
        except Exception:
            self.state.admin_health = None
            self.state.admin_instances = []

        sel = self._selected_challenge()
        if sel and sel.get("topicId"):
            await self._load_topic_detail(str(sel["topicId"]), render_after=False)

        self._render_all_chrome()
        self._set_feedback("success", f"Loaded {len(self.state.topics)} topics and {len(self.state.challenges)} challenges.")
        if self.state.admin_health and self.state.admin_health.get("k3sEnabled"):
            self.run_worker(self._refresh_k3s_worker(), exclusive=True)

    async def _refresh_k3s_worker(self) -> None:
        self.state.k3s_pods = await self._fetch_k3s_pods()
        self._render_sidebar()
        self._render_admin_and_cluster_views()

    async def _load_topic_detail(self, topic_id: str, render_after: bool = True) -> None:
        get_topic = getattr(self.client, "get_topic", None)
        if not get_topic:
            return
        try:
            self._topic_cache[topic_id] = await asyncio.to_thread(get_topic, topic_id)
            if render_after:
                self._render_inspector()
        except Exception:
            pass

    async def _fetch_k3s_pods(self) -> list[tuple[str, str, str, str]]:
        try:
            proc = await asyncio.to_thread(
                __import__("subprocess").run,
                ["kubectl", "get", "pods", "-A", "-l", "eh.managed=true", "--no-headers"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            pods: list[tuple[str, str, str, str]] = []
            if proc.returncode == 0 and proc.stdout.strip():
                for line in proc.stdout.strip().splitlines():
                    parts = line.split()
                    if len(parts) >= 4:
                        pods.append((parts[0], parts[1], parts[2], parts[3]))
            return pods
        except Exception:
            return []

    async def _run_launch(self, cid: str) -> None:
        try:
            inst = await asyncio.to_thread(self.client.launch_instance, cid)
            self._set_feedback("success", f"Launched {cid} -> {inst.get('accessUrl', '')}")
            await self._refresh_worker()
        except Exception as exc:
            self._set_feedback("error", f"Launch failed: {exc}")

    async def _run_extend(self, inst_id: str) -> None:
        try:
            await asyncio.to_thread(self.client.extend_instance, inst_id)
            self._set_feedback("success", f"Extended instance TTL by +30m.")
            await self._refresh_worker()
        except Exception as exc:
            self._set_feedback("error", f"Extend failed: {exc}")

    async def _run_stop(self, inst_id: str, short_id: str) -> None:
        try:
            await asyncio.to_thread(self.client.stop_instance, inst_id)
            self._set_feedback("success", f"Stopped and cleaned instance {short_id}.")
            await self._refresh_worker()
        except Exception as exc:
            self._set_feedback("error", f"Stop failed: {exc}")

    async def _run_complete_doc(self, topic_id: str, doc_slug: str) -> None:
        try:
            await asyncio.to_thread(self.client.complete_doc, topic_id, doc_slug)
            self._topic_cache.pop(topic_id, None)
            self._set_feedback("success", f"Marked reading module '{doc_slug}' complete.")
            await self._refresh_worker()
        except Exception as exc:
            self._set_feedback("error", f"Module update failed: {exc}")

    async def _run_sync(self) -> None:
        try:
            res = await asyncio.to_thread(self.client.sync_content)
            self._topic_cache.clear()
            self._set_feedback("success", f"Synced {res.get('topicsSynced', 0)} topics, {res.get('challengesSynced', 0)} challenges.")
            await self._refresh_worker()
        except Exception as exc:
            self._set_feedback("error", f"Sync failed: {exc}")

    async def _run_reap(self) -> None:
        try:
            await asyncio.to_thread(self.client.admin_reap)
            self._set_feedback("success", "Reaped expired labs and reconciled Caddy routes.")
            await self._refresh_worker()
        except Exception as exc:
            self._set_feedback("error", f"Reap failed: {exc}")

    async def _run_toggle_tunnel(self, enable: bool) -> None:
        try:
            await asyncio.to_thread(self.client.toggle_quick_tunnel, enable)
            self._set_feedback("success", f"Quick tunnel {'started' if enable else 'stopped'}.")
            await self._refresh_worker()
        except Exception as exc:
            self._set_feedback("error", f"Tunnel toggle failed: {exc}")

    async def _tail_logs(self, inst_id: str) -> None:
        drawer = self.query_one("#log-drawer", RichLog)
        try:
            def _read() -> list[tuple[str, str]]:
                out = []
                for idx, item in enumerate(self.client.stream_instance_events(inst_id)):
                    out.append(item)
                    if idx >= 50:
                        break
                return out

            for evt, data in await asyncio.to_thread(_read):
                drawer.write(f"[{evt}] {data}")
            self._set_feedback("success", f"Finished tailing log snapshot for {inst_id[:8]}.")
        except Exception as exc:
            drawer.write(f"Stream closed: {exc}")
            self._set_feedback("warning", f"Log stream closed: {exc}")


def main() -> None:
    EthicalHackingTui().run()


if __name__ == "__main__":
    main()
