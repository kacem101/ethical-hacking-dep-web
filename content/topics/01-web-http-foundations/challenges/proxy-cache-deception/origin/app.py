"""Acme Analytics Origin Service."""

import json
import secrets
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FLAG_PATH = Path("/run/secrets/eh_flag")
OPS_KEY = secrets.token_hex(24)
OPS_COOKIE = secrets.token_urlsafe(24)
DEMO_COOKIE = "demo-member-session"
SESSIONS: dict[str, dict[str, str]] = {
    DEMO_COOKIE: {"username": "demo", "role": "analyst", "apiKey": "ak_demo_readonly_1024"},
    OPS_COOKIE: {"username": "ops-admin", "role": "ops_admin", "apiKey": OPS_KEY},
}

STYLE_CSS = "body { font-family: system-ui, sans-serif; background: #10141f; color: #e2e8f0; margin: 2rem auto; max-width: 780px; }\n.card { border: 1px solid #293548; padding: 1.25rem; border-radius: 10px; background: #161d2f; }\n"
APP_JS = """async function refreshProfile() {
  const res = await fetch('/api/account/me');
  const data = await res.json();
  document.getElementById('acct').textContent = JSON.stringify(data, null, 2);
}
document.getElementById('report-form')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  const path = document.getElementById('path').value;
  const r = await fetch('/support/report', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ path }) });
  document.getElementById('report-status').textContent = JSON.stringify(await r.json());
});
refreshProfile();
"""

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Acme Analytics Console</title>
  <link rel="stylesheet" href="/assets/style.css" />
</head>
<body>
  <h1>Acme Cloud Metrics</h1>
  <div class="card">
    <h3>Active Account Context</h3>
    <pre id="acct">Loading...</pre>
  </div>
  <div class="card" style="margin-top:1rem;">
    <h3>Report UI Rendering Glitch to Ops</h3>
    <form id="report-form">
      <input id="path" value="/assets/style.css" style="width:70%;padding:.4rem;" />
      <button type="submit">Notify Ops Reviewer</button>
    </form>
    <p id="report-status"></p>
  </div>
  <script src="/assets/app.js"></script>
</body>
</html>
"""


class OriginHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/health":
            self._json(200, {"status": "ok"})
            return

        if path == "/_ops/session":
            self._json(200, {"cookie": f"session={OPS_COOKIE}"})
            return

        if path == "/":
            self._send_bytes(200, "text/html; charset=utf-8", INDEX_HTML.encode("utf-8"), cookie=f"session={DEMO_COOKIE}; Path=/")
            return

        if path == "/assets/style.css":
            self._send_bytes(200, "text/css; charset=utf-8", STYLE_CSS.encode("utf-8"), cache="public, max-age=30")
            return

        if path == "/assets/app.js":
            self._send_bytes(200, "application/javascript; charset=utf-8", APP_JS.encode("utf-8"), cache="public, max-age=30")
            return

        # Route discrepancy: matches any path prefixed with /api/account/me (including /api/account/me/anything.css)
        if path == "/api/account/me" or path.startswith("/api/account/me/"):
            sess = self._session_from_cookie()
            if not sess:
                self._json(401, {"error": "Authentication required"})
                return
            self._json(200, sess, cache="no-store")
            return

        if path == "/api/admin/audit-vault":
            if self.headers.get("X-Admin-Key") != OPS_KEY:
                self._json(403, {"error": "Valid ops X-Admin-Key required"})
                return
            flag_val = FLAG_PATH.read_text(encoding="utf-8").strip() if FLAG_PATH.exists() else "EH{dev_cache_deception}"
            self._json(200, {"vault": "sealed", "flag": flag_val})
            return

        self._json(404, {"error": "Route not found"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/support/report":
            self._json(404, {"error": "Not found"})
            return

        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            self._json(400, {"error": "Invalid JSON body"})
            return

        rel_path = str(payload.get("path", "")).strip()
        if not rel_path.startswith("/") or rel_path.startswith("//") or ".." in rel_path:
            self._json(400, {"error": "Provide a normalized relative /path to inspect"})
            return

        try:
            req = urllib.request.Request(
                "http://ops-bot:9000/review",
                data=json.dumps({"path": rel_path}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                bot_res = json.loads(resp.read().decode("utf-8"))
            self._json(200, {"reviewed": True, "path": rel_path, "botStatus": bot_res.get("status")})
        except Exception as exc:
            self._json(502, {"error": f"Ops reviewer unavailable: {exc}"})

    def _session_from_cookie(self) -> dict[str, str] | None:
        cookie_hdr = self.headers.get("Cookie", "")
        for part in cookie_hdr.split(";"):
            k, _, v = part.strip().partition("=")
            if k == "session" and v in SESSIONS:
                return SESSIONS[v]
        return None

    def _json(self, code: int, obj: dict, cache: str = "no-store") -> None:
        self._send_bytes(code, "application/json", json.dumps(obj).encode("utf-8"), cache=cache)

    def _send_bytes(self, code: int, content_type: str, raw: bytes, cache: str = "no-store", cookie: str | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", cache)
        self.send_header("Content-Length", str(len(raw)))
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), OriginHandler).serve_forever()
