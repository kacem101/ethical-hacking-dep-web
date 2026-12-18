"""TeamVault Multi-Tenant Workspace Portal."""

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DB_PATH = Path("/data/teamvault.db")
FLAG_PATH = Path("/run/secrets/eh_flag")
DB_LOCK = threading.Lock()
JWT_SECRET = secrets.token_bytes(24)

APP_JS = """async function initPortal() {
  const token = localStorage.getItem('tv_token');
  const statusEl = document.getElementById('status');
  if (!token) {
    statusEl.textContent = 'Sign in or register an analyst workspace account to view tenant directories.';
    return;
  }
  const [profRes, orgRes] = await Promise.all([
    fetch('/api/v2/profile', { headers: { Authorization: 'Bearer ' + token } }),
    fetch('/api/v2/workspaces', { headers: { Authorization: 'Bearer ' + token } }),
  ]);
  if (!profRes.ok) {
    localStorage.removeItem('tv_token');
    return;
  }
  const prof = await profRes.json();
  const orgs = await orgRes.json();
  document.getElementById('profile-json').textContent = JSON.stringify(prof, null, 2);
  document.getElementById('orgs-json').textContent = JSON.stringify(orgs, null, 2);
}

async function registerDemo(e) {
  e.preventDefault();
  const username = document.getElementById('uname').value.trim();
  const password = document.getElementById('upass').value;
  const r = await fetch('/api/v2/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
  const data = await r.json();
  if (data.token) {
    localStorage.setItem('tv_token', data.token);
    initPortal();
  } else {
    document.getElementById('status').textContent = data.error || 'Registration error';
  }
}

async function updateDisplayName(e) {
  e.preventDefault();
  const token = localStorage.getItem('tv_token');
  const displayName = document.getElementById('dname').value;
  const r = await fetch('/api/v2/profile', {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
    body: JSON.stringify({ displayName }),
  });
  document.getElementById('status').textContent = JSON.stringify(await r.json());
  initPortal();
}

document.getElementById('reg-form')?.addEventListener('submit', registerDemo);
document.getElementById('patch-form')?.addEventListener('submit', updateDisplayName);
initPortal();
"""

EXPORT_CLIENT_JS = """// TeamVault Export Client v2 Helper
// Computes client digest tag before calling GET /api/v2/orgs/<slug>/export
export async function computeExportSig(orgSlug) {
  const input = new TextEncoder().encode("tv:" + orgSlug + ":export-v2");
  const digest = await crypto.subtle.digest("SHA-256", input);
  return Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, "0")).join("");
}
"""

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>TeamVault SaaS Console</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0b1120; color: #e2e8f0; margin: 2rem auto; max-width: 820px; padding: 0 1rem; }
    .panel { border: 1px solid #1e293b; border-radius: 10px; background: #111827; padding: 1.2rem; margin-bottom: 1rem; }
    input { padding: .5rem .7rem; border-radius: 6px; border: 1px solid #334155; background: #0f172a; color: #f8fafc; }
    button { padding: .5rem .9rem; border-radius: 6px; border: none; background: #6366f1; color: #fff; font-weight: 600; cursor: pointer; }
    pre { background: #020617; padding: .8rem; border-radius: 8px; overflow-x: auto; font-size: .85rem; }
  </style>
</head>
<body>
  <h1>TeamVault Cloud Workspaces</h1>
  <p id="status">Loading workspace...</p>
  <div class="panel">
    <h3>Register Analyst Account</h3>
    <form id="reg-form" style="display:flex;gap:.5rem;">
      <input id="uname" placeholder="username" required />
      <input id="upass" type="password" placeholder="password" required />
      <button type="submit">Create Workspace</button>
    </form>
  </div>
  <div class="panel">
    <h3>Profile Settings</h3>
    <form id="patch-form" style="display:flex;gap:.5rem;">
      <input id="dname" placeholder="Display name" />
      <button type="submit">Save Profile</button>
    </form>
    <pre id="profile-json">{}</pre>
  </div>
  <div class="panel">
    <h3>Tenant Directory</h3>
    <pre id="orgs-json">[]</pre>
  </div>
  <script type="module" src="/static/export-client.js"></script>
  <script type="module" src="/static/app.js"></script>
</body>
</html>
"""


def _sign_token(username: str) -> str:
    sig = hmac.new(JWT_SECRET, username.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{username}.{sig}"


def _verify_token(auth_hdr: str) -> str | None:
    if not auth_hdr.startswith("Bearer "):
        return None
    raw = auth_hdr[7:].strip()
    username, sep, sig = raw.partition(".")
    if not sep or not username:
        return None
    expected = hmac.new(JWT_SECRET, username.encode("utf-8"), hashlib.sha256).hexdigest()
    return username if hmac.compare_digest(expected, sig) else None


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    flag_val = FLAG_PATH.read_text(encoding="utf-8").strip() if FLAG_PATH.exists() else "EH{dev_mass_assignment}"
    with DB_LOCK:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password_hash TEXT NOT NULL, profile_json TEXT NOT NULL)")
        cur.execute("CREATE TABLE IF NOT EXISTS orgs (slug TEXT PRIMARY KEY, name TEXT NOT NULL, export_secret TEXT NOT NULL)")
        cur.execute("DELETE FROM orgs")
        cur.executemany(
            "INSERT INTO orgs VALUES (?, ?, ?)",
            [
                ("sandbox-starter", "Sandbox Starter Org", "non-sensitive-sandbox-report"),
                ("security-ops", "Security Compliance Root Org", flag_val),
            ],
        )
        conn.commit()
        conn.close()


class TeamVaultHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        if path == "/health":
            self._json(200, {"status": "ok"})
            return
        if path == "/":
            self._text(200, "text/html; charset=utf-8", INDEX_HTML)
            return
        if path == "/static/app.js":
            self._text(200, "application/javascript; charset=utf-8", APP_JS)
            return
        if path == "/static/export-client.js":
            self._text(200, "application/javascript; charset=utf-8", EXPORT_CLIENT_JS)
            return

        user = _verify_token(self.headers.get("Authorization", ""))
        if not user:
            self._json(401, {"error": "Bearer token required"})
            return

        if path == "/api/v2/profile":
            prof = self._load_profile(user)
            if not prof:
                self._json(404, {"error": "User not found"})
                return
            self._json(200, prof)
            return

        if path == "/api/v2/workspaces":
            with DB_LOCK:
                conn = sqlite3.connect(DB_PATH)
                rows = conn.execute("SELECT slug, name FROM orgs ORDER BY slug").fetchall()
                conn.close()
            self._json(200, {"workspaces": [{"slug": r[0], "name": r[1]} for r in rows]})
            return

        if path.startswith("/api/v2/orgs/") and path.endswith("/export"):
            slug = path[len("/api/v2/orgs/") : -len("/export")].strip("/")
            prof = self._load_profile(user)
            if not prof:
                self._json(404, {"error": "Profile missing"})
                return
            scopes = prof.get("scopes") or []
            if "org:export" not in scopes and prof.get("role") != "admin":
                self._json(403, {"error": "Missing org:export scope in profile"})
                return
            expected_sig = hashlib.sha256(f"tv:{slug}:export-v2".encode("utf-8")).hexdigest()
            provided_sig = self.headers.get("X-Export-Sig", "").strip().lower()
            if not hmac.compare_digest(expected_sig, provided_sig):
                self._json(403, {"error": "Invalid or missing X-Export-Sig integrity digest"})
                return
            with DB_LOCK:
                conn = sqlite3.connect(DB_PATH)
                row = conn.execute("SELECT slug, name, export_secret FROM orgs WHERE slug = ?", (slug,)).fetchone()
                conn.close()
            if not row:
                self._json(404, {"error": "Organization not found"})
                return
            self._json(200, {"orgSlug": row[0], "orgName": row[1], "complianceArtifact": row[2]})
            return

        self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        if path != "/api/v2/auth/register":
            self._json(404, {"error": "Not found"})
            return

        payload = self._read_json()
        if payload is None:
            return
        username = str(payload.get("username", "")).strip()
        password = str(payload.get("password", ""))
        if not username or len(password) < 4:
            self._json(400, {"error": "Provide username and password (>= 4 chars)"})
            return

        pw_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
        profile = {
            "username": username,
            "displayName": username,
            "role": "member",
            "orgSlug": "sandbox-starter",
            "scopes": ["org:read"],
        }
        with DB_LOCK:
            conn = sqlite3.connect(DB_PATH)
            exists = conn.execute("SELECT password_hash FROM users WHERE username = ?", (username,)).fetchone()
            if exists:
                conn.close()
                if exists[0] != pw_hash:
                    self._json(409, {"error": "Username already exists"})
                    return
            else:
                conn.execute("INSERT INTO users VALUES (?, ?, ?)", (username, pw_hash, json.dumps(profile)))
                conn.commit()
                conn.close()

        self._json(201, {"username": username, "token": _sign_token(username)})

    def do_PATCH(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        if path != "/api/v2/profile":
            self._json(404, {"error": "Not found"})
            return

        user = _verify_token(self.headers.get("Authorization", ""))
        if not user:
            self._json(401, {"error": "Bearer token required"})
            return
        payload = self._read_json()
        if payload is None:
            return

        # Superficial denylist checks only "role" and "isAdmin", forgetting companion "scopes" & "orgSlug"
        for blocked in ("role", "isAdmin", "username"):
            if blocked in payload:
                self._json(403, {"error": f"Updating protected field '{blocked}' is forbidden"})
                return

        with DB_LOCK:
            conn = sqlite3.connect(DB_PATH)
            row = conn.execute("SELECT profile_json FROM users WHERE username = ?", (user,)).fetchone()
            if not row:
                conn.close()
                self._json(404, {"error": "User not found"})
                return
            prof = json.loads(row[0])
            prof.update(payload)
            conn.execute("UPDATE users SET profile_json = ? WHERE username = ?", (json.dumps(prof), user))
            conn.commit()
            conn.close()

        self._json(200, prof)

    def _load_profile(self, username: str) -> dict | None:
        with DB_LOCK:
            conn = sqlite3.connect(DB_PATH)
            row = conn.execute("SELECT profile_json FROM users WHERE username = ?", (username,)).fetchone()
            conn.close()
        return json.loads(row[0]) if row else None

    def _read_json(self) -> dict | None:
        length = int(self.headers.get("Content-Length", "0"))
        try:
            obj = json.loads(self.rfile.read(length).decode("utf-8"))
            return obj if isinstance(obj, dict) else None
        except Exception:
            self._json(400, {"error": "Invalid JSON body"})
            return None

    def _text(self, code: int, ctype: str, body: str) -> None:
        raw = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _json(self, code: int, obj: dict) -> None:
        self._text(code, "application/json", json.dumps(obj))


if __name__ == "__main__":
    init_db()
    ThreadingHTTPServer(("0.0.0.0", 8080), TeamVaultHandler).serve_forever()
