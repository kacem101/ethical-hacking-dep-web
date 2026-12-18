"""Interactive Management TUI (ehtui) built with Textual following cli-tui-ux standards."""

from __future__ import annotations

import asyncio
import os
import subprocess
from typing import Any

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, DataTable, Input, Label, RichLog, Static, TabbedContent, TabPane

from eh_tooling.client import ApiError, RangeApiClient, default_api_url
from eh_tooling.tui.banner import render_banner


class ConfirmModal(ModalScreen[bool]):
    """Accessible modal for destructive/state-mutating confirmations."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
        Binding("y", "confirm", "Confirm"),
        Binding("n", "cancel", "Cancel"),
    ]

    def __init__(self, prompt_text: str) -> None:
        super().__init__()
        self._prompt_text = prompt_text

    def compose(self) -> ComposeResult:
        with Vertical(id="modal-box"):
            yield Label(self._prompt_text, id="modal-prompt")
            with Horizontal(id="modal-buttons"):
                yield Button("Confirm [y]", variant="error", id="btn-yes")
                yield Button("Cancel [Esc]", variant="default", id="btn-no")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "btn-yes")

    def action_confirm(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)


class HelpModal(ModalScreen[None]):
    """Keyboard shortcut reference overlay."""

    BINDINGS = [
        Binding("escape", "close", "Close"),
        Binding("question_mark", "close", "Close"),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="modal-box"):
            yield Static(
                "[bold #10B981]Ethical Hacking TUI Keybindings[/]\n\n"
                "  [bold]1-5[/]   Switch operational tabs\n"
                "  [bold]j / k[/] Move selection down / up\n"
                "  [bold]/[/]     Focus filter search input\n"
                "  [bold]r[/]     Refresh data / Reconcile routes\n"
                "  [bold]s[/]     Sync content/topics into DB\n"
                "  [bold]l[/]     Launch selected challenge\n"
                "  [bold]e[/]     Extend selected instance (+30m)\n"
                "  [bold]k[/]     Stop & remove selected instance\n"
                "  [bold]g[/]     Tail SSE logs for selected instance\n"
                "  [bold]?[/]     Toggle help overlay\n"
                "  [bold]q[/]     Quit cleanly",
                id="help-content",
            )
            yield Button("Close [Esc]", id="btn-close")

    def on_button_pressed(self, _: Button.Pressed) -> None:
        self.dismiss(None)

    def action_close(self) -> None:
        self.dismiss(None)


class EthicalHackingTui(App[None]):
    """Main Textual application for Ethical Hacking Range operations."""

    CSS = """
    Screen {
        background: #090C10;
        color: #E2E8F0;
    }
    #banner {
        height: auto;
        padding: 0 1;
        border-bottom: solid #1E293B;
        background: #0F141B;
    }
    #status-strip {
        height: 3;
        padding: 0 1;
        background: #0F141B;
        border-bottom: solid #1E293B;
    }
    .health-card {
        width: 1fr;
        content-align: center middle;
        border: solid #1E293B;
        margin: 0 1 0 0;
        height: 3;
    }
    #split-challenges {
        height: 1fr;
    }
    #challenges-left {
        width: 1fr;
    }
    #challenges-right {
        width: 1fr;
        border-left: solid #1E293B;
        padding: 0 1;
        overflow-y: auto;
    }
    DataTable {
        height: 1fr;
        background: #090C10;
    }
    #filter-input {
        dock: top;
        margin: 0 0 1 0;
        background: #06080B;
        border: solid #334155;
    }
    #log-drawer {
        height: 10;
        border-top: solid #1E293B;
        background: #06080B;
    }
    #key-footer {
        dock: bottom;
        height: 1;
        background: #0F141B;
        color: #94A3B8;
        padding: 0 1;
        border-top: solid #1E293B;
    }
    #modal-box {
        width: 60;
        height: auto;
        padding: 1 2;
        background: #0F141B;
        border: solid #10B981;
        align: center middle;
    }
    #modal-buttons {
        height: auto;
        margin-top: 1;
    }
    """

    BINDINGS = [
        Binding("1", "tab('tab-overview')", "Overview"),
        Binding("2", "tab('tab-challenges')", "Challenges"),
        Binding("3", "tab('tab-instances')", "Instances"),
        Binding("4", "tab('tab-k3s')", "K3s"),
        Binding("5", "tab('tab-tunnels')", "Tunnels"),
        Binding("j", "cursor_down", "Down", show=False),
        Binding("k", "cursor_up", "Up", show=False),
        Binding("slash", "focus_filter", "Filter"),
        Binding("r", "refresh_all", "Refresh"),
        Binding("s", "sync_repo", "Sync"),
        Binding("l", "launch_selected", "Launch"),
        Binding("e", "extend_selected", "Extend"),
        Binding("x", "kill_selected", "Stop"),
        Binding("g", "stream_logs", "Logs"),
        Binding("question_mark", "help", "Help"),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(self, api_url: str | None = None, token: str | None = None, client: RangeApiClient | None = None) -> None:
        super().__init__()
        self.client = client or RangeApiClient(base_url=api_url or default_api_url(), token=token)
        self._challenges: list[dict[str, Any]] = []
        self._instances: list[dict[str, Any]] = []
        self._health: dict[str, Any] = {}

    def compose(self) -> ComposeResult:
        yield Static(render_banner(120), id="banner")
        with TabbedContent(id="tabs"):
            with TabPane("1 Overview", id="tab-overview"):
                with Horizontal(id="status-strip"):
                    yield Static("API: --", id="card-api", classes="health-card")
                    yield Static("Postgres: --", id="card-db", classes="health-card")
                    yield Static("Caddy: --", id="card-caddy", classes="health-card")
                    yield Static("K3s: --", id="card-k3s", classes="health-card")
                yield RichLog(id="ops-log", highlight=True, markup=True)
            with TabPane("2 Topics & Challenges", id="tab-challenges"):
                yield Input(placeholder="Filter challenges by ID, pillar, or tag (press /)...", id="filter-input")
                with Horizontal(id="split-challenges"):
                    with Vertical(id="challenges-left"):
                        yield DataTable(id="challenges-table", cursor_type="row")
                    with Vertical(id="challenges-right"):
                        yield Static("Select a challenge to inspect details & writeup preview.", id="challenge-detail")
            with TabPane("3 Live Instances", id="tab-instances"):
                yield DataTable(id="instances-table", cursor_type="row")
                yield RichLog(id="log-drawer", highlight=False, markup=False)
            with TabPane("4 K3s Cluster", id="tab-k3s"):
                yield DataTable(id="k3s-table", cursor_type="row")
            with TabPane("5 Tunnels & Routes", id="tab-tunnels"):
                yield Static("Loading tunnel status...", id="tunnel-status")
        yield Static(
            "[1-5] Tabs  [j/k] Nav  [/] Filter  [s] Sync  [l] Launch  [e] +30m  [x] Stop  [g] Logs  [?] Help  [q] Quit",
            id="key-footer",
        )

    def on_mount(self) -> None:
        ct = self.query_one("#challenges-table", DataTable)
        ct.add_columns("ID", "Pillar", "Diff", "Driver", "Pts", "Title")
        it = self.query_one("#instances-table", DataTable)
        it.add_columns("ShortID", "User", "Challenge", "Driver", "Origin", "Status", "Expires")
        kt = self.query_one("#k3s-table", DataTable)
        kt.add_columns("Namespace", "Pod", "Ready", "Status")
        self._update_banner()
        self.call_later(self.action_refresh_all)

    def on_resize(self, _: Any) -> None:
        self._update_banner()

    def _update_banner(self) -> None:
        width = max(40, self.size.width)
        mode = str(self._health.get("exposureMode", "Localhost"))
        active = int(self._health.get("activeInstances", len(self._instances)))
        max_labs = int(self._health.get("maxTotalActiveLabs", 25))
        self.query_one("#banner", Static).update(render_banner(width, mode, active, max_labs))

    def action_tab(self, tab_id: str) -> None:
        self.query_one("#tabs", TabbedContent).active = tab_id

    def action_focus_filter(self) -> None:
        self.action_tab("tab-challenges")
        self.query_one("#filter-input", Input).focus()

    def action_cursor_down(self) -> None:
        for table_id in ("#challenges-table", "#instances-table", "#k3s-table"):
            t = self.query_one(table_id, DataTable)
            if t.has_focus:
                t.action_cursor_down()
                return

    def action_cursor_up(self) -> None:
        for table_id in ("#challenges-table", "#instances-table", "#k3s-table"):
            t = self.query_one(table_id, DataTable)
            if t.has_focus:
                t.action_cursor_up()
                return

    def action_help(self) -> None:
        self.push_screen(HelpModal())

    def action_refresh_all(self) -> None:
        self.run_worker(self._refresh_worker(), exclusive=True)

    async def _refresh_worker(self) -> None:
        ops = self.query_one("#ops-log", RichLog)
        try:
            self._challenges = await asyncio.to_thread(self.client.list_challenges)
            self._populate_challenges()
            self.query_one("#card-api", Static).update("API: ✓ ONLINE")
        except Exception as exc:
            self.query_one("#card-api", Static).update("API: ✗ OFFLINE")
            ops.write(f"[#EF4444]API unreachable:[/] {exc}")

        try:
            self._health = await asyncio.to_thread(self.client.admin_health)
            self._instances = await asyncio.to_thread(self.client.admin_instances)
            self._populate_instances()
            self.query_one("#card-db", Static).update(f"Postgres: {'✓ OK' if self._health.get('databaseOk') else '✗ ERR'}")
            self.query_one("#card-caddy", Static).update(f"Caddy: {'✓ OK' if self._health.get('caddyOk') else '✗ ERR'}")
            self.query_one("#card-k3s", Static).update(f"K3s: {'✓ ON' if self._health.get('k3sEnabled') else 'OFF'}")
            tun = self._health.get("tunnel", {})
            self.query_one("#tunnel-status", Static).update(
                f"Exposure Mode: {self._health.get('exposureMode')}\n"
                f"Tunnel Mode:   {tun.get('mode', '--')}\n"
                f"Running:       {tun.get('isRunning', False)}\n"
                f"Public URL:    {tun.get('publicUrl') or 'Localhost (*.labs.localhost:8080)'}\n"
                f"Upstream:      {tun.get('targetUrl') or 'http://eh-caddy:8080'}"
            )
            self._update_banner()
        except ApiError as exc:
            ops.write(f"[#F59E0B]Admin view requires admin token:[/] {exc.detail}")
        except Exception as exc:
            ops.write(f"[#94A3B8]Admin refresh note:[/] {exc}")

        await self._refresh_k3s_table()

    async def _refresh_k3s_table(self) -> None:
        kt = self.query_one("#k3s-table", DataTable)
        kt.clear()
        try:
            proc = await asyncio.to_thread(
                subprocess.run,
                ["kubectl", "get", "pods", "-A", "-l", "eh.managed=true", "--no-headers"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                for line in proc.stdout.strip().splitlines():
                    parts = line.split()
                    if len(parts) >= 4:
                        kt.add_row(parts[0], parts[1], parts[2], parts[3])
        except Exception:
            pass

    def _populate_challenges(self, query: str = "") -> None:
        table = self.query_one("#challenges-table", DataTable)
        table.clear()
        q = query.strip().lower()
        for c in self._challenges:
            hay = f"{c['id']} {c['title']} {c['pillar']} {' '.join(c.get('tags', []))}".lower()
            if q and q not in hay:
                continue
            table.add_row(
                c["id"],
                c["pillar"].upper(),
                c["difficulty"],
                c["driver"],
                str(c["points"]),
                c["title"],
                key=c["id"],
            )

    def _populate_instances(self) -> None:
        table = self.query_one("#instances-table", DataTable)
        table.clear()
        for i in self._instances:
            table.add_row(
                i["shortId"],
                i["username"],
                i["challengeId"],
                i["driver"],
                i["accessUrl"],
                i["status"],
                str(i["expiresAtUtc"])[:19],
                key=str(i["id"]),
            )

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "filter-input":
            self._populate_challenges(event.value)

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.data_table.id == "challenges-table" and event.row_key:
            cid = str(event.row_key.value)
            chal = next((c for c in self._challenges if c["id"] == cid), None)
            if chal:
                self.query_one("#challenge-detail", Static).update(
                    f"[bold #10B981]{chal['title']}[/] ({chal['id']})\n"
                    f"Pillar: {chal['pillar'].upper()} · Driver: {chal['driver']} · {chal['points']} pts\n\n"
                    f"{chal['summary']}\n\n"
                    f"Tags: {', '.join(chal.get('tags', []))}\n"
                    f"Press [bold]l[/] to launch a test instance."
                )

    def action_sync_repo(self) -> None:
        ops = self.query_one("#ops-log", RichLog)
        try:
            res = self.client.sync_content()
            ops.write(f"[#10B981]Synced:[/] {res['topicsSynced']} topics, {res['challengesSynced']} challenges")
            self.action_refresh_all()
        except Exception as exc:
            ops.write(f"[#EF4444]Sync error:[/] {exc}")

    def action_launch_selected(self) -> None:
        table = self.query_one("#challenges-table", DataTable)
        if table.cursor_row < 0 or not self._challenges:
            return
        row_key = table.coordinate_to_cell_key((table.cursor_row, 0)).row_key
        cid = str(row_key.value)
        ops = self.query_one("#ops-log", RichLog)
        try:
            inst = self.client.launch_instance(cid)
            ops.write(f"[#10B981]Launched[/] {cid} -> {inst['accessUrl']} (Host: {inst['hostHeader']})")
            self.action_refresh_all()
        except Exception as exc:
            ops.write(f"[#EF4444]Launch error:[/] {exc}")

    def action_extend_selected(self) -> None:
        table = self.query_one("#instances-table", DataTable)
        if table.cursor_row < 0 or not self._instances:
            return
        inst_id = str(table.coordinate_to_cell_key((table.cursor_row, 0)).row_key.value)
        self.client.extend_instance(inst_id)
        self.action_refresh_all()

    def action_kill_selected(self) -> None:
        table = self.query_one("#instances-table", DataTable)
        if table.cursor_row < 0 or not self._instances:
            return
        inst_id = str(table.coordinate_to_cell_key((table.cursor_row, 0)).row_key.value)

        def on_confirm(ok: bool) -> None:
            if ok:
                self.client.stop_instance(inst_id)
                self.action_refresh_all()

        self.push_screen(ConfirmModal(f"Stop and remove instance {inst_id}?"), on_confirm)

    def action_stream_logs(self) -> None:
        table = self.query_one("#instances-table", DataTable)
        if table.cursor_row < 0 or not self._instances:
            return
        inst_id = str(table.coordinate_to_cell_key((table.cursor_row, 0)).row_key.value)
        drawer = self.query_one("#log-drawer", RichLog)
        drawer.clear()
        drawer.write(f"Streaming SSE logs for {inst_id}...")
        self.run_worker(self._tail_logs(inst_id), exclusive=True)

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
        except Exception as exc:
            drawer.write(f"Stream closed: {exc}")


def main() -> None:
    EthicalHackingTui().run()


if __name__ == "__main__":
    main()
