"""CipherDocs Workspace Audit Portal and Ticket Verification Service."""

import json
import os
import secrets
import sqlite3
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from cryptography.hazmat.primitives import padding as crypto_padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

DB_PATH = Path("/data/cipherdocs.db")
DB_LOCK = threading.Lock()
AES_KEY = os.urandom(32)
BOOT_NONCE = secrets.token_hex(4)
KMS_AUTH = "kms-bridge-secret-v9"

VAULT_JS = """async function loadWorkspaces() {
  const res = await fetch('/api/workspaces');
  const data = await res.json();
  document.getElementById('ws-list').textContent = JSON.stringify(data.workspaces, null, 2);
}

async function createWorkspace(e) {
  e.preventDefault();
  const name = document.getElementById('ws-name').value.trim();
  const sortPref = document.getElementById('ws-sort').value.trim();
  const res = await fetch('/api/workspaces', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, sortPref }),
  });
  const created = await res.json();
  if (created.id) {
    document.getElementById('ws-id').value = created.id;
  }
  document.getElementById('ws-out').textContent = JSON.stringify(created, null, 2);
  loadWorkspaces();
}

async function runReport() {
  const wsId = document.getElementById('ws-id').value;
  const res = await fetch('/api/audit/report?ws=' + encodeURIComponent(wsId));
  document.getElementById('rep-out').textContent = JSON.stringify(await res.json(), null, 2);
}

async function checkTicket() {
  const ticket = document.getElementById('ticket-hex').value.trim();
  const res = await fetch('/api/tickets/exchange', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ticket }),
  });
  document.getElementById('tkt-out').textContent = JSON.stringify(await res.json(), null, 2);
}

document.getElementById('ws-form')?.addEventListener('submit', createWorkspace);
window.runReport = runReport;
window.checkTicket = checkTicket;
loadWorkspaces();
"""

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>CipherDocs Audit Vault</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; margin: 2rem auto; max-width: 820px; padding: 0 1rem; }
    .card { border: 1px solid #334155; border-radius: 10px; background: #1e293b; padding: 1.25rem; margin-bottom: 1rem; }
    input { width: 100%; box-sizing: border-box; margin: .4rem 0 .8rem; padding: .5rem; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: #f8fafc; font-family: monospace; }
    button { padding: .5rem 1rem; border-radius: 6px; border: none; background: #f43f5e; color: #fff; font-weight: 700; cursor: pointer; }
    pre { background: #020617; padding: .8rem; border-radius: 8px; overflow-x: auto; font-size: .85rem; }
  </style>
</head>
<body>
  <h1>CipherDocs Zero-Trust Audit Console</h1>
  <div class="card">
    <h3>Workspaces &amp; Sort Presets</h3>
    <form id="ws-form">
      <input id="ws-name" value="security-audit" />
      <input id="ws-sort" value="id" />
      <button type="submit">Create Workspace</button>
    </form>
    <pre id="ws-out"></pre>
    <pre id="ws-list">[]</pre>
  </div>
  <div class="card">
    <h3>Audit Report Generator</h3>
    <input id="ws-id" value="1" />
    <button type="button" onclick="runReport()">Generate Audit Report</button>
    <pre id="rep-out"></pre>
  </div>
  <div class="card">
    <h3>KMS Ticket Exchange</h3>
    <input id="ticket-hex" placeholder="Hex AES-CBC ticket token..." />
    <button type="button" onclick="checkTicket()">Exchange Ticket</button>
    <pre id="tkt-out"></pre>
  </div>
  <script src="/static/vault.js"></script>
</body>
</html>
"""


def encrypt_ticket(obj: dict) -> str:
    raw = json.dumps(obj, separators=(",", ":")).encode("utf-8")
    padder = crypto_padding.PKCS7(128).padder()
    padded = padder.update(raw) + padder.finalize()
    iv = os.urandom(16)
    enc = Cipher(algorithms.AES(AES_KEY), modes.CBC(iv)).encryptor()
    ct = enc.update(padded) + enc.finalize()
    return (iv + ct).hex()


def decrypt_ticket(hex_str: str) -> tuple[str | None, dict | None]:
    try:
        blob = bytes.fromhex(hex_str.strip())
    except ValueError:
        return "Malformed hex encoding", None
    if len(blob) < 32 or len(blob) % 16 != 0:
        return "Invalid ciphertext length", None
    iv, ct = blob[:16], blob[16:]
    dec = Cipher(algorithms.AES(AES_KEY), modes.CBC(iv)).decryptor()
    padded = dec.update(ct) + dec.finalize()
    unpadder = crypto_padding.PKCS7(128).unpadder()
    try:
        raw = unpadder.update(padded) + unpadder.finalize()
    except ValueError:
        return "Decryption padding error", None
    try:
        parsed = json.loads(raw.decode("utf-8"))
        if not isinstance(parsed, dict):
            return "Corrupt ticket structure", None
        return None, parsed
    except Exception:
        return "Corrupt ticket JSON", None


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    seed_blob = encrypt_ticket({"r": "viewer", "n": BOOT_NONCE})
    with DB_LOCK:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("CREATE TABLE IF NOT EXISTS workspaces (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, sort_pref TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS audit_events (id INTEGER PRIMARY KEY, event_name TEXT NOT NULL, severity TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS kms_vault_tickets (id INTEGER PRIMARY KEY, label TEXT NOT NULL, token_hex TEXT NOT NULL)")
        conn.execute("DELETE FROM workspaces")
        conn.execute("DELETE FROM audit_events")
        conn.execute("DELETE FROM kms_vault_tickets")
        conn.execute("INSERT INTO workspaces (name, sort_pref) VALUES (?, ?)", ("default-sandbox", "id"))
        conn.executemany(
            "INSERT INTO audit_events VALUES (?, ?, ?)",
            [(1, "workspace_initialized", "info"), (2, "kms_rotation_check", "low")],
        )
        conn.execute("INSERT INTO kms_vault_tickets VALUES (?, ?, ?)", (1, "seed-viewer-ticket", seed_blob))
        conn.commit()
        conn.close()


class PortalHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path == "/health":
            self._json(200, {"status": "ok"})
            return
        if path == "/":
            self._send(200, "text/html; charset=utf-8", INDEX_HTML.encode("utf-8"))
            return
        if path == "/static/vault.js":
            self._send(200, "application/javascript; charset=utf-8", VAULT_JS.encode("utf-8"))
            return
        if path == "/api/workspaces":
            with DB_LOCK:
                conn = sqlite3.connect(DB_PATH)
                rows = conn.execute("SELECT id, name FROM workspaces ORDER BY id").fetchall()
                conn.close()
            self._json(200, {"workspaces": [{"id": r[0], "name": r[1]} for r in rows]})
            return
        if path == "/api/audit/report":
            qs = urllib.parse.parse_qs(parsed.query)
            ws_raw = qs.get("ws", ["1"])[0]
            try:
                ws_id = int(ws_raw)
            except ValueError:
                self._json(400, {"error": "Invalid workspace id"})
                return
            with DB_LOCK:
                conn = sqlite3.connect(DB_PATH)
                ws = conn.execute("SELECT sort_pref FROM workspaces WHERE id = ?", (ws_id,)).fetchone()
                if not ws:
                    conn.close()
                    self._json(404, {"error": "Workspace not found"})
                    return
                sort_pref = ws[0]
                try:
                    # Second-order SQL execution interpolating stored workspace sort_pref
                    rows = conn.execute(f"SELECT id, event_name, severity FROM audit_events ORDER BY {sort_pref}").fetchall()
                    conn.close()
                    self._json(200, {"ok": True, "events": [{"id": r[0], "event": r[1], "severity": r[2]} for r in rows]})
                except sqlite3.Error:
                    conn.close()
                    self._json(400, {"ok": False, "error": "Report sort specification error"})
            return

        self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b""
        try:
            body = json.loads(raw.decode("utf-8"))
        except Exception:
            self._json(400, {"error": "Invalid JSON body"})
            return

        if path == "/api/workspaces":
            name = str(body.get("name", "ws")).strip() or "ws"
            sort_pref = str(body.get("sortPref", "id")).strip() or "id"
            with DB_LOCK:
                conn = sqlite3.connect(DB_PATH)
                cur = conn.execute("INSERT INTO workspaces (name, sort_pref) VALUES (?, ?)", (name, sort_pref))
                ws_id = cur.lastrowid
                conn.commit()
                conn.close()
            self._json(201, {"id": ws_id, "name": name})
            return

        if path == "/api/tickets/exchange":
            ticket_hex = str(body.get("ticket", ""))
            err, data = decrypt_ticket(ticket_hex)
            if err:
                self._json(400, {"error": err})
                return
            assert data is not None
            if data.get("n") != BOOT_NONCE:
                self._json(403, {"error": "Ticket session nonce mismatch"})
                return
            if data.get("r") != "kms_root" or data.get("o") != "export":
                self._json(403, {"error": "Ticket role lacks kms_root export privilege"})
                return
            req = urllib.request.Request("http://kms-signer:9000/internal/kms/export", headers={"X-Kms-Internal": KMS_AUTH})
            with urllib.request.urlopen(req, timeout=4) as kresp:
                out = json.loads(kresp.read().decode("utf-8"))
            self._json(200, out)
            return

        self._json(404, {"error": "Not found"})

    def _send(self, code: int, ctype: str, raw: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        if self.headers.get("Connection", "").lower() == "close":
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(raw)

    def _json(self, code: int, obj: dict) -> None:
        self._send(code, "application/json", json.dumps(obj).encode("utf-8"))


if __name__ == "__main__":
    init_db()
    ThreadingHTTPServer(("0.0.0.0", 8080), PortalHandler).serve_forever()
