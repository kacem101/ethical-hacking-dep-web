"""CloudShop SSO Storefront & Enterprise Credit Ledger."""

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import jwt

DB_PATH = Path("/data/store.db")
DB_LOCK = threading.Lock()
SESSION_SECRET = secrets.token_bytes(24)
VAULT_AUTH = "store-vault-secret-auth-2026"

AUTH_JS = """async function guestSsoLogin() {
  const res = await fetch('/api/sso/guest-token');
  const { id_token } = await res.json();
  const cb = await fetch('/api/sso/callback', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id_token }),
  });
  const data = await cb.json();
  if (data.sessionToken) {
    localStorage.setItem('cs_session', data.sessionToken);
    refreshState();
  }
}

async function refreshState() {
  const tok = localStorage.getItem('cs_session');
  if (!tok) return;
  const r = await fetch('/api/account', { headers: { Authorization: 'Bearer ' + tok } });
  if (r.ok) {
    document.getElementById('acct').textContent = JSON.stringify(await r.json(), null, 2);
  }
}

async function claimPromo() {
  const tok = localStorage.getItem('cs_session');
  const code = document.getElementById('promo').value;
  const r = await fetch('/api/coupons/claim', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + tok },
    body: JSON.stringify({ code }),
  });
  document.getElementById('out').textContent = JSON.stringify(await r.json(), null, 2);
  refreshState();
}

async function unlockVault() {
  const tok = localStorage.getItem('cs_session');
  const r = await fetch('/api/vault/unlock', { method: 'POST', headers: { Authorization: 'Bearer ' + tok } });
  document.getElementById('out').textContent = JSON.stringify(await r.json(), null, 2);
  refreshState();
}

async function saveSnippet() {
  const title = document.getElementById('snip-title').value;
  const payload = JSON.parse(document.getElementById('snip-body').value);
  const r = await fetch('/api/snippets', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, payload }),
  });
  document.getElementById('out').textContent = JSON.stringify(await r.json(), null, 2);
}

window.guestSsoLogin = guestSsoLogin;
window.claimPromo = claimPromo;
window.unlockVault = unlockVault;
window.saveSnippet = saveSnippet;
refreshState();
"""

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>CloudShop Enterprise Store</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; margin: 2rem auto; max-width: 820px; padding: 0 1rem; }
    .card { border: 1px solid #334155; border-radius: 10px; background: #1e293b; padding: 1.25rem; margin-bottom: 1rem; }
    input, textarea { width: 100%; box-sizing: border-box; margin: .4rem 0 .8rem; padding: .5rem; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: #f8fafc; font-family: monospace; }
    button { padding: .5rem .9rem; border-radius: 6px; border: none; background: #818cf8; color: #0f172a; font-weight: 700; cursor: pointer; margin-right: .4rem; }
    pre { background: #020617; padding: .8rem; border-radius: 8px; overflow-x: auto; font-size: .85rem; }
  </style>
</head>
<body>
  <h1>CloudShop SSO &amp; License Marketplace</h1>
  <div class="card">
    <button onclick="guestSsoLogin()">Sign in with Guest SSO</button>
    <pre id="acct">{}</pre>
  </div>
  <div class="card">
    <h3>Promo Credits &amp; Enterprise Vault (Cost: 150 Credits)</h3>
    <input id="promo" value="WELCOME25" />
    <button onclick="claimPromo()">Redeem Promo (+25)</button>
    <button onclick="unlockVault()">Unlock Enterprise Key (150 Credits)</button>
    <pre id="out"></pre>
  </div>
  <div class="card">
    <h3>Public JSON Snippet Tool</h3>
    <input id="snip-title" value="widget-theme" />
    <textarea id="snip-body" rows="3">{"theme": "midnight"}</textarea>
    <button onclick="saveSnippet()">Publish JSON Snippet</button>
  </div>
  <script src="/static/auth.js"></script>
</body>
</html>
"""


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with DB_LOCK:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("CREATE TABLE IF NOT EXISTS accounts (username TEXT PRIMARY KEY, tier TEXT NOT NULL, credits INTEGER NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS coupon_claims (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL, code TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS snippets (id TEXT PRIMARY KEY, payload_json TEXT NOT NULL)")
        conn.commit()
        conn.close()


def _sign_sess(username: str) -> str:
    sig = hmac.new(SESSION_SECRET, username.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{username}.{sig}"


def _verify_sess(hdr: str) -> str | None:
    if not hdr.startswith("Bearer "):
        return None
    u, sep, sig = hdr[7:].strip().partition(".")
    if not sep or not u:
        return None
    exp = hmac.new(SESSION_SECRET, u.encode("utf-8"), hashlib.sha256).hexdigest()
    return u if hmac.compare_digest(exp, sig) else None


class StoreHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path == "/health":
            self._json(200, {"status": "ok"})
            return
        if path == "/":
            self._text(200, "text/html; charset=utf-8", INDEX_HTML)
            return
        if path == "/static/auth.js":
            self._text(200, "application/javascript; charset=utf-8", AUTH_JS)
            return
        if path == "/api/sso/config":
            with urllib.request.urlopen("http://idp:9000/.well-known/openid-configuration", timeout=3) as resp:
                self._text(200, "application/json", resp.read().decode("utf-8"))
            return
        if path == "/api/sso/guest-token":
            with urllib.request.urlopen("http://idp:9000/token?sub=guest", timeout=3) as resp:
                self._text(200, "application/json", resp.read().decode("utf-8"))
            return
        if path.startswith("/api/snippets/"):
            sid = path[len("/api/snippets/") :].strip("/")
            with DB_LOCK:
                conn = sqlite3.connect(DB_PATH)
                row = conn.execute("SELECT payload_json FROM snippets WHERE id = ?", (sid,)).fetchone()
                conn.close()
            if not row:
                self._json(404, {"error": "Snippet not found"})
                return
            self._text(200, "application/json", row[0])
            return
        if path == "/api/account":
            user = _verify_sess(self.headers.get("Authorization", ""))
            if not user:
                self._json(401, {"error": "Bearer sessionToken required"})
                return
            with DB_LOCK:
                conn = sqlite3.connect(DB_PATH)
                row = conn.execute("SELECT username, tier, credits FROM accounts WHERE username = ?", (user,)).fetchone()
                conn.close()
            if not row:
                self._json(404, {"error": "Account missing"})
                return
            self._json(200, {"username": row[0], "tier": row[1], "credits": row[2]})
            return

        self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/snippets":
            body = self._read_json()
            if body is None or not isinstance(body.get("payload"), dict):
                self._json(400, {"error": "Expected JSON object payload field"})
                return
            sid = uuid.uuid4().hex[:12]
            raw_json = json.dumps(body["payload"])
            with DB_LOCK:
                conn = sqlite3.connect(DB_PATH)
                conn.execute("INSERT INTO snippets VALUES (?, ?)", (sid, raw_json))
                conn.commit()
                conn.close()
            self._json(201, {"id": sid, "url": f"/api/snippets/{sid}"})
            return

        if path == "/api/sso/callback":
            body = self._read_json()
            if body is None or not body.get("id_token"):
                self._json(400, {"error": "Provide id_token"})
                return
            tok = str(body["id_token"])
            try:
                hdr = jwt.get_unverified_header(tok)
                jku = str(hdr.get("jku", ""))
                kid = str(hdr.get("kid", ""))
                p_jku = urllib.parse.urlparse(jku)
                # Flawed jku validation: checks scheme + substring "idp" anywhere in URL rather than strict host!
                if p_jku.scheme not in ("http", "https") or "idp" not in jku:
                    self._json(403, {"error": "Untrusted jku key source; must belong to idp"})
                    return
                with urllib.request.urlopen(jku, timeout=4) as kresp:
                    jwks = json.loads(kresp.read().decode("utf-8"))
                keys = jwks.get("keys") or []
                key_dict = next((k for k in keys if k.get("kid") == kid), keys[0] if keys else None)
                if not key_dict:
                    self._json(401, {"error": "Matching JWK kid not found"})
                    return
                jwk_key = jwt.PyJWK.from_dict(key_dict)
                claims = jwt.decode(tok, jwk_key.key, algorithms=["RS256"], options={"verify_aud": False})
            except Exception as exc:
                self._json(401, {"error": f"Token verification failed: {exc}"})
                return

            sub = str(claims.get("sub", "")).strip() or "guest"
            tier = str(claims.get("tier", "standard"))
            initial_credits = 50 if tier == "vip_member" else 10
            with DB_LOCK:
                conn = sqlite3.connect(DB_PATH)
                existing = conn.execute("SELECT credits FROM accounts WHERE username = ?", (sub,)).fetchone()
                if not existing:
                    conn.execute("INSERT INTO accounts VALUES (?, ?, ?)", (sub, tier, initial_credits))
                else:
                    conn.execute("UPDATE accounts SET tier = ? WHERE username = ?", (tier, sub))
                conn.commit()
                conn.close()
            self._json(200, {"username": sub, "tier": tier, "sessionToken": _sign_sess(sub)})
            return

        if path == "/api/coupons/claim":
            user = _verify_sess(self.headers.get("Authorization", ""))
            if not user:
                self._json(401, {"error": "Bearer sessionToken required"})
                return
            body = self._read_json()
            if body is None or str(body.get("code", "")) != "WELCOME25":
                self._json(400, {"error": "Invalid promo code"})
                return

            with DB_LOCK:
                conn = sqlite3.connect(DB_PATH)
                acct = conn.execute("SELECT tier FROM accounts WHERE username = ?", (user,)).fetchone()
                claimed = conn.execute(
                    "SELECT 1 FROM coupon_claims WHERE username = ? AND code = ?",
                    (user, "WELCOME25"),
                ).fetchone()
                conn.close()

            if not acct or acct[0] != "vip_member":
                self._json(403, {"error": "VIP tier membership required for promo redemption"})
                return
            if claimed:
                self._json(409, {"error": "Promo code WELCOME25 already redeemed"})
                return

            # Simulated fraud telemetry pause outside lock -> classic TOCTOU race window!
            time.sleep(0.10)

            with DB_LOCK:
                conn = sqlite3.connect(DB_PATH)
                conn.execute("INSERT INTO coupon_claims (username, code) VALUES (?, ?)", (user, "WELCOME25"))
                conn.execute("UPDATE accounts SET credits = credits + 25 WHERE username = ?", (user,))
                new_bal = conn.execute("SELECT credits FROM accounts WHERE username = ?", (user,)).fetchone()[0]
                conn.commit()
                conn.close()
            self._json(200, {"redeemed": True, "added": 25, "credits": new_bal})
            return

        if path == "/api/vault/unlock":
            user = _verify_sess(self.headers.get("Authorization", ""))
            if not user:
                self._json(401, {"error": "Bearer sessionToken required"})
                return
            with DB_LOCK:
                conn = sqlite3.connect(DB_PATH)
                row = conn.execute("SELECT tier, credits FROM accounts WHERE username = ?", (user,)).fetchone()
                if not row or row[0] != "vip_member":
                    conn.close()
                    self._json(403, {"error": "VIP tier required"})
                    return
                if row[1] < 150:
                    conn.close()
                    self._json(402, {"error": f"Insufficient credits ({row[1]}/150 required)"})
                    return
                conn.execute("UPDATE accounts SET credits = credits - 150 WHERE username = ?", (user,))
                conn.commit()
                conn.close()

            req = urllib.request.Request("http://vault:9000/internal/secret", headers={"X-Vault-Auth": VAULT_AUTH})
            with urllib.request.urlopen(req, timeout=4) as vresp:
                data = json.loads(vresp.read().decode("utf-8"))
            self._json(200, data)
            return

        self._json(404, {"error": "Not found"})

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
    ThreadingHTTPServer(("0.0.0.0", 8080), StoreHandler).serve_forever()
