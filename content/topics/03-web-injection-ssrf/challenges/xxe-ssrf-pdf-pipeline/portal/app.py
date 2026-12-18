"""Enterprise XML Receipt Ingestion Portal."""

import json
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from lxml import etree

BLOCKED_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0", "signer"}

APP_JS = """document.getElementById('xml-form')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  const xml = document.getElementById('xml-body').value;
  const r = await fetch('/api/receipts/import', {
    method: 'POST',
    headers: { 'Content-Type': 'application/xml' },
    body: xml,
  });
  document.getElementById('xml-out').textContent = JSON.stringify(await r.json(), null, 2);
});

document.getElementById('hook-form')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  const url = document.getElementById('hook-url').value;
  const r = await fetch('/api/webhooks/ping', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url }),
  });
  document.getElementById('hook-out').textContent = JSON.stringify(await r.json(), null, 2);
});
"""

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>VeriBill Receipt Portal</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; margin: 2rem auto; max-width: 820px; padding: 0 1rem; }
    .card { border: 1px solid #334155; border-radius: 10px; background: #1e293b; padding: 1.25rem; margin-bottom: 1rem; }
    textarea, input { width: 100%; box-sizing: border-box; margin: .4rem 0 .8rem; padding: .55rem; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: #f8fafc; font-family: monospace; }
    button { padding: .55rem 1rem; border-radius: 6px; border: none; background: #38bdf8; color: #0f172a; font-weight: 700; cursor: pointer; }
    pre { background: #020617; padding: .8rem; border-radius: 8px; overflow-x: auto; font-size: .85rem; }
    a { color: #7dd3fc; }
  </style>
</head>
<body>
  <h1>VeriBill Enterprise Receipt Pipeline</h1>
  <div class="card">
    <h3>Import Supplier XML Receipt</h3>
    <form id="xml-form">
      <textarea id="xml-body" rows="6">&lt;?xml version="1.0"?&gt;
&lt;receipt&gt;
  &lt;supplier&gt;Acme Supply Co&lt;/supplier&gt;
  &lt;amount&gt;142.50&lt;/amount&gt;
  &lt;notes&gt;Standard monthly invoice&lt;/notes&gt;
&lt;/receipt&gt;</textarea>
      <button type="submit">Validate &amp; Import XML</button>
    </form>
    <pre id="xml-out"></pre>
  </div>
  <div class="card">
    <h3>Webhook Callback Diagnostic</h3>
    <form id="hook-form">
      <input id="hook-url" value="http://portal:8080/health" />
      <button type="submit">Ping Callback URL</button>
    </form>
    <pre id="hook-out"></pre>
    <p><small><a href="/api/redirect?to=/health">Partner redirect health endpoint</a></small></p>
  </div>
  <script src="/static/app.js"></script>
</body>
</html>
"""


class PortalHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/health":
            self._json(200, {"status": "ok"})
            return
        if parsed.path == "/":
            self._send_bytes(200, "text/html; charset=utf-8", INDEX_HTML.encode("utf-8"))
            return
        if parsed.path == "/static/app.js":
            self._send_bytes(200, "application/javascript; charset=utf-8", APP_JS.encode("utf-8"))
            return
        if parsed.path == "/api/redirect":
            qs = urllib.parse.parse_qs(parsed.query)
            to_url = qs.get("to", ["/"])[0]
            self.send_response(302)
            self.send_header("Location", to_url)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(length) if length > 0 else b""

        if parsed.path == "/api/receipts/import":
            try:
                parser = etree.XMLParser(resolve_entities=True, load_dtd=True, no_network=False)
                root = etree.fromstring(raw_body, parser=parser)
                supplier = (root.findtext("supplier") or "").strip()
                amount = (root.findtext("amount") or "").strip()
                notes = (root.findtext("notes") or "").strip()
                self._json(200, {"supplier": supplier, "amount": amount, "notes": notes})
            except Exception as exc:
                self._json(400, {"error": f"XML parse error: {exc}"})
            return

        if parsed.path == "/api/webhooks/ping":
            try:
                payload = json.loads(raw_body.decode("utf-8"))
            except Exception:
                self._json(400, {"error": "Invalid JSON body"})
                return

            target = str(payload.get("url", "")).strip()
            custom_hdrs = payload.get("headers") if isinstance(payload.get("headers"), dict) else {}
            parsed_target = urllib.parse.urlparse(target)
            if parsed_target.scheme not in ("http", "https") or not parsed_target.hostname:
                self._json(400, {"error": "Invalid callback URL"})
                return

            # Flawed check: inspects initial hostname string only; follows HTTP 302 redirects automatically!
            if parsed_target.hostname.lower() in BLOCKED_HOSTS:
                self._json(403, {"error": f"Host '{parsed_target.hostname}' is blocked by egress policy."})
                return

            try:
                req = urllib.request.Request(target, headers={str(k): str(v) for k, v in custom_hdrs.items()})
                with urllib.request.urlopen(req, timeout=4) as resp:
                    body = resp.read().decode("utf-8", errors="replace")
                self._json(200, {"status": resp.status, "body": body})
            except Exception as exc:
                self._json(502, {"error": str(exc)})
            return

        self._json(404, {"error": "Not found"})

    def _send_bytes(self, code: int, ctype: str, raw: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _json(self, code: int, obj: dict) -> None:
        self._send_bytes(code, "application/json", json.dumps(obj).encode("utf-8"))


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), PortalHandler).serve_forever()
