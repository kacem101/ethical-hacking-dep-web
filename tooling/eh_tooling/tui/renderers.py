"""Pure formatting renderers for TUI header, sidebar, inspector, metrics, and status bars."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from eh_tooling.tui.state import TuiState, ViewId, format_ttl_remaining
from eh_tooling.tui.theme import (
    ThemePalette,
    difficulty_label,
    driver_label,
    paint,
    solve_status_label,
    status_token,
    truncate_text,
    writeup_status_label,
)

NAV_ITEMS: list[tuple[ViewId, str, str]] = [
    ("overview", "1", "Overview"),
    ("catalog", "2", "Catalog"),
    ("labs", "3", "My Labs"),
    ("admin", "4", "Admin Ops"),
    ("cluster", "5", "Cluster"),
]


def render_header_lines(state: TuiState, palette: ThemePalette, width: int) -> tuple[str, str]:
    view_title = dict((v, lbl) for v, _, lbl in NAV_ITEMS).get(state.active_view, "Overview")
    mode = str((state.admin_health or {}).get("exposureMode", "Localhost"))
    theme_tag = "ANSI-16" if state.use_ansi_theme else "Plum"

    line1_left = f"{paint('ETHICAL HACKING RANGE', palette.text_primary, bold=True)}  {paint('·', palette.text_muted)}  {paint(view_title, palette.selection, bold=True)}"
    line1_right = f"{paint(f'Mode: {mode}', palette.text_secondary)}  {paint('│', palette.border)}  {paint(f'Theme: {theme_tag} [F2]', palette.text_muted)}"

    if width < 90:
        top = f"{paint('EH RANGE', palette.text_primary, bold=True)} · {paint(view_title, palette.selection, bold=True)}   {paint(mode, palette.info)}"
    else:
        top = f"{line1_left}    {line1_right}"

    if state.user:
        uname = str(state.user.get("username", "member"))
        role = str(state.user.get("role", "member"))
        user_part = f"{paint('User:', palette.text_muted)} {paint(uname, palette.text_primary, bold=True)} {paint(f'({role})', palette.category if role == 'admin' else palette.info)}"
    else:
        user_part = f"{paint('Guest session', palette.text_muted)} {paint('[a] Sign in', palette.info)}"

    labs_part = (
        status_token("●", f"Labs {state.active_labs_count}/{state.max_labs_per_user}", "selection", palette)
        if state.active_labs_count > 0
        else paint(f"Labs {state.active_labs_count}/{state.max_labs_per_user}", palette.text_secondary)
    )

    solved_count = sum(1 for c in state.challenges if c.get("isSolved"))
    total_chals = len(state.challenges)
    docs_done = sum(int(t.get("docsCompleted", 0)) for t in state.topics)
    docs_total = sum(int(t.get("docsCount", 0)) for t in state.topics)
    progress_part = f"{paint(f'Modules {docs_done}/{docs_total}', palette.info)}  {paint(f'Solved {solved_count}/{total_chals}', palette.success)}"

    if width < 90:
        sub = f"{user_part}  {paint('│', palette.border)}  {labs_part}"
    else:
        sub = f"{user_part}  {paint('│', palette.border)}  {labs_part}  {paint('│', palette.border)}  {progress_part}"
    return top, sub


def render_nav_strip(state: TuiState, palette: ThemePalette) -> str:
    chunks: list[str] = []
    for vid, key, label in NAV_ITEMS:
        suffix = f" ({state.active_labs_count})" if vid == "labs" and state.active_labs_count > 0 else ""
        text = f"[{key}] {label}{suffix}"
        if state.active_view == vid:
            chunks.append(paint(f"> {text}", palette.selection, bold=True))
        else:
            chunks.append(paint(text, palette.text_secondary))
    return "   ".join(chunks)


def render_sidebar_health(state: TuiState, palette: ThemePalette) -> list[str]:
    lines: list[str] = []
    h = state.admin_health
    api_reachable = bool(state.challenges or h)
    lines.append(
        status_token("✓", "API Online", "success", palette)
        if api_reachable
        else status_token("×", "API Offline", "error", palette)
    )

    if h:
        lines.append(
            status_token("✓", "Postgres", "success", palette)
            if h.get("databaseOk")
            else status_token("×", "Postgres", "error", palette)
        )
        lines.append(
            status_token("✓", "Caddy Proxy", "success", palette)
            if h.get("caddyOk")
            else status_token("×", "Caddy Proxy", "error", palette)
        )
        if h.get("k3sEnabled"):
            lines.append(status_token("●", f"K3s ({len(state.k3s_pods)} pods)", "category", palette))
        else:
            lines.append(status_token("·", "K3s Off", "muted", palette, bold=False))
    else:
        lines.append(status_token("i", "Sign in Admin", "muted", palette, bold=False))
    return lines


def render_filter_chips(state: TuiState, palette: ThemePalette) -> str:
    f = state.filters
    pillar_lbl = paint(f"[p] Pillar:{f.pillar}", palette.info if f.pillar != "all" else palette.text_secondary)
    status_lbl = paint(f"[v] State:{f.status}", palette.selection if f.status != "all" else palette.text_secondary)
    wu_lbl = paint(f"[w] Writeup:{f.writeup}", palette.category if f.writeup != "all" else palette.text_secondary)
    tag_lbl = paint(f"[t] Tag:#{f.tag}" if f.tag != "all" else "[t] Tag:all", palette.category if f.tag != "all" else palette.text_secondary)
    clear_lbl = paint("  [c] Clear", palette.warning) if f.is_filtered else ""
    return f"{pillar_lbl}   {status_lbl}   {wu_lbl}   {tag_lbl}{clear_lbl}"


def render_challenge_inspector(
    chal: dict[str, Any] | None,
    topic_detail: dict[str, Any] | None,
    palette: ThemePalette,
    width: int = 42,
) -> tuple[str, str]:
    if not chal:
        return (
            "Inspector",
            paint(
                "No challenge selected.\n\nUse ↑/↓ or j/k to highlight an item, or press / to search by keyword or #tag.",
                palette.text_muted,
            ),
        )

    title = str(chal.get("title", chal.get("id", "Challenge")))
    cid = str(chal.get("id", ""))
    lines: list[str] = [
        paint(truncate_text(title, max(24, width - 4)), palette.text_primary, bold=True),
        paint(f"ID: {cid}  ·  {chal.get('points', 0)} pts", palette.text_muted),
        "",
        f"Status      {solve_status_label(chal, palette)}",
        f"Writeup     {writeup_status_label(chal, palette)}",
        f"Difficulty  {difficulty_label(str(chal.get('difficulty', 'easy')), palette)}",
        f"Runtime     {driver_label(str(chal.get('driver', 'docker')), palette)} ({chal.get('protocol', 'http')})",
        f"Track       {paint(str(chal.get('topicTitle') or chal.get('topicId', '')), palette.info)}",
    ]

    tags = [f"#{t}" for t in chal.get("tags", [])]
    if tags:
        lines.append(f"Tags        {paint(' '.join(tags), palette.category)}")

    active_inst = chal.get("activeInstance")
    if active_inst:
        ttl_txt, soon, _ = format_ttl_remaining(str(active_inst.get("expiresAtUtc", "")))
        ttl_color = palette.warning if soon else palette.info
        cli_cmd = f'curl -H "Host: {active_inst.get("hostHeader", "")}" http://127.0.0.1:8080/'
        lines.extend(
            [
                "",
                paint("LIVE INSTANCE", palette.selection, bold=True),
                f"ShortID     {paint(str(active_inst.get('shortId', '')), palette.selection)}",
                f"TTL Left    {paint(ttl_txt, ttl_color, bold=soon)}",
                f"URL         {paint(str(active_inst.get('accessUrl', '')), palette.info)}",
                f"CLI         {paint(cli_cmd, palette.text_secondary)}",
            ]
        )

    summary = str(chal.get("summary", "")).strip()
    if summary:
        lines.extend(["", paint("Summary", palette.text_secondary, bold=True), paint(summary, palette.text_secondary)])

    if topic_detail and topic_detail.get("docs"):
        lines.extend(["", paint("Topic Reading Modules [m complete next]", palette.info, bold=True)])
        for d in topic_detail["docs"]:
            done = bool(d.get("completed"))
            tok = status_token("✓", "READ", "info", palette) if done else status_token("·", "UNREAD", "muted", palette, bold=False)
            lines.append(f"  {tok}  {truncate_text(str(d.get('title', d.get('slug', ''))), max(18, width - 16))}")

    lines.extend(
        [
            "",
            paint("Actions", palette.text_muted, bold=True),
            paint("  [l] Launch   [f] Submit Flag   [o] Writeup   [G] Guide", palette.text_secondary),
            paint("  [m] Mark Next Doc Read   [e/+30m] [x/Stop]", palette.text_muted),
        ]
    )
    return (f"Inspector · {cid}", "\n".join(lines))


def render_instance_inspector(
    inst: dict[str, Any] | None,
    palette: ThemePalette,
    is_admin_row: bool = False,
) -> tuple[str, str]:
    if not inst:
        return (
            "Instance Details",
            paint(
                "No running lab selected.\n\nSwitch to [2 Catalog] and press [l] to launch an isolated lab.",
                palette.text_muted,
            ),
        )

    short_id = str(inst.get("shortId", ""))
    ttl_txt, soon, expired = format_ttl_remaining(str(inst.get("expiresAtUtc", "")))
    ttl_col = palette.error if expired else palette.warning if soon else palette.info
    challenge_label = str(inst.get("challengeTitle") or inst.get("challengeId", ""))
    lines = [
        paint(challenge_label, palette.text_primary, bold=True),
        paint(f"UUID: {inst.get('id', '')}", palette.text_muted),
        "",
        f"State       {status_token('●', str(inst.get('status', 'running')).upper(), 'selection', palette)}",
        f"ShortID     {paint(short_id, palette.selection, bold=True)}",
        f"Runtime     {driver_label(str(inst.get('driver', 'docker')), palette)}",
        f"TTL Left    {paint(ttl_txt, ttl_col, bold=soon or expired)}",
        f"Access URL  {paint(str(inst.get('accessUrl', '')), palette.info)}",
        f"Host Header {paint(str(inst.get('hostHeader', '')), palette.text_secondary)}",
    ]
    if is_admin_row and inst.get("username"):
        lines.append(f"Owner       {paint(str(inst['username']), palette.category)}")
    cli_probe = f'  curl -H "Host: {inst.get("hostHeader", "")}" http://127.0.0.1:8080/'
    lines.extend(
        [
            "",
            paint("CLI Probe", palette.text_muted, bold=True),
            paint(cli_probe, palette.text_secondary),
            "",
            paint("Actions", palette.text_muted, bold=True),
            paint("  [e] Extend +30m   [x] Stop Lab   [g] Tail Logs", palette.text_secondary),
            paint("  [f] Submit Flag for this challenge", palette.text_secondary),
        ]
    )
    return (f"Instance · {short_id}", "\n".join(lines))


def render_activity_line(state: TuiState, palette: ThemePalette) -> str:
    fb = state.feedback
    ts = f" ({fb.timestamp})" if fb.timestamp else ""
    if fb.level == "running":
        badge = status_token("…", "RUNNING", "info", palette)
    elif fb.level == "success":
        badge = status_token("✓", "SUCCESS", "success", palette)
    elif fb.level == "warning":
        badge = status_token("!", "WARNING", "warning", palette)
    elif fb.level == "error":
        badge = status_token("×", "ERROR", "error", palette)
    elif fb.level == "cancelled":
        badge = status_token("-", "CANCELLED", "muted", palette)
    else:
        badge = status_token("i", "READY", "info", palette, bold=False)
    return f"{badge}  {paint(fb.message + ts, palette.text_secondary)}"


def render_footer_shortcuts(view: ViewId, is_narrow: bool, palette: ThemePalette) -> str:
    if is_narrow:
        narrow_map = {
            "catalog": "Enter Inspect  / Search  l Launch  f Flag  G Guide  ? Help  q Quit",
            "labs": "Enter Inspect  e +30m  x Stop  g Logs  f Flag  ? Help  q Quit",
            "admin": "Enter Inspect  s Sync  R Reap  e +30m  x Stop  ? Help  q Quit",
            "cluster": "Enter Inspect  T Tunnel  r Refresh  1-5 View  ? Help  q Quit",
        }
        keys = narrow_map.get(view, "1-5 View  / Search  a Sign In  l Launch  r Refresh  ? Help  q Quit")
        return paint(keys, palette.text_muted)

    if view == "catalog":
        keys = "↑↓/jk Select  Tab Pane  / Search  p/v/w/t Filters  l Launch  f Flag  o WU  G Guide  ? Help  q Quit"
    elif view == "labs":
        keys = "↑↓/jk Select  Tab Pane  e +30m  x Stop  g Tail Logs  f Submit Flag  r Refresh  ? Help  q Quit"
    elif view == "admin":
        keys = "↑↓/jk Select  Tab Pane  s Sync Content  R Reap Expired  e +30m  x Stop  r Refresh  ? Help  q Quit"
    elif view == "cluster":
        keys = "↑↓/jk Select  Tab Pane  T Toggle Quick Tunnel  r Refresh  1-5 View  ? Help  q Quit"
    else:
        keys = "1-5 View  Tab Pane  / Search Catalog  a Sign In  l Launch  r Refresh  F2 Theme  ? Help  q Quit"
    return paint(keys, palette.text_muted)


def render_tunnel_card(state: TuiState, palette: ThemePalette) -> str:
    if not state.admin_health:
        return paint(
            "! Admin credentials required to inspect tunnel & cluster state.\n\nPress [a] to sign in with an Admin account.",
            palette.warning,
        )
    h = state.admin_health
    tun = h.get("tunnel") or {}
    is_running = bool(tun.get("isRunning"))
    lines = [
        paint("Cluster Exposure & Cloudflare Tunnel", palette.text_primary, bold=True),
        "",
        f"Exposure Mode   {paint(str(h.get('exposureMode', 'Localhost')), palette.info)}",
        f"Active Labs     {paint(str(h.get('activeInstances', 0)), palette.selection)} / {h.get('maxTotalActiveLabs', 25)}",
        f"Tunnel Status   {status_token('●', 'RUNNING', 'success', palette) if is_running else status_token('·', 'STOPPED', 'muted', palette, bold=False)}",
        f"Tunnel Mode     {paint(str(tun.get('mode', '--')), palette.text_secondary)}",
        f"Public URL      {paint(str(tun.get('publicUrl') or 'Localhost (*.labs.localhost:8080)'), palette.category)}",
        f"Upstream        {paint(str(tun.get('targetUrl') or 'http://eh-caddy:8080'), palette.text_secondary)}",
        "",
        paint("Press [T] to toggle Cloudflare Quick Tunnel   |   [r] Refresh K3s pods", palette.text_muted),
    ]
    return "\n".join(lines)
