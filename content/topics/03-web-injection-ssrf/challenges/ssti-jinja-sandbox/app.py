"""LedgerForge B2B Invoice Customization Studio."""

import html
import json
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from jinja2 import Environment

BLOCKED_TOKENS = ("{{", "}}", "__", "import", "subprocess", "popen", "eval", "exec", "open", "system")
JINJA_ENV = Environment(autoescape=False)

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>LedgerForge Invoice Studio</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; margin: 2rem auto; max-width: 780px; padding: 0 1rem; }
    .box { border: 1px solid #334155; border-radius: 10px; background: #1e293b; padding: 1.25rem; }
    input, textarea { width: 100%; box-sizing: border-box; margin: .4rem 0 .9rem; padding: .55rem; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: #f8fafc; }
    button { padding: .6rem 1.1rem; border-radius: 6px; border: none; background: #10b981; color: #052e16; font-weight: 700; cursor: pointer; }
    #preview { margin-top: 1.2rem; padding: 1rem; border-radius: 8px; background: #020617; border: 1px solid #334155; }
  </style>
</head>
<body>
  <h1>LedgerForge Invoice Studio</h1>
  <div class="box">
    <form id="inv-form">
      <label>Client Company</label>
      <input id="company" value="Northwind Logistics" />
      <label>Invoice Total ($)</label>
      <input id="amount" value="490.00" />
      <label>Custom Footer Note</label>
      <textarea id="footer" rows="3">Thank you for your prompt remittance within 30 days.</textarea>
      <button type="submit">Render Preview</button>
    </form>
    <div id="preview">Invoice preview appears here.</div>
  </div>
  <script>
    document.getElementById('inv-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const body = {
        company: document.getElementById('company').value,
        amount: document.getElementById('amount').value,
        footer: document.getElementById('footer').value,
      };
      const res = await fetch('/api/invoice/preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const data = await res.json();
      document.getElementById('preview').textContent = data.rendered || data.error;
    });
  </script>
</body>
</html>
"""


class StudioHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        if path == "/health":
            self._json(200, {"status": "ok"})
            return
        if path == "/":
            raw = INDEX_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        if path != "/api/invoice/preview":
            self._json(404, {"error": "Not found"})
            return

        length = int(self.headers.get("Content-Length", "0"))
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            self._json(400, {"error": "Malformed JSON payload"})
            return

        company = html.escape(str(data.get("company", "Client")))
        amount = html.escape(str(data.get("amount", "0.00")))
        footer = str(data.get("footer", ""))

        lowered = footer.lower()
        for banned in BLOCKED_TOKENS:
            if banned in lowered:
                self._json(400, {"error": "Footer note rejected by template policy filter."})
                return

        try:
            rendered_footer = JINJA_ENV.from_string(footer).render(company=company, amount=amount)
            self._json(200, {"rendered": f"INVOICE | {company} | ${amount} | {rendered_footer}"})
        except Exception:
            self._json(400, {"error": "Template syntax failed to render."})

    def _json(self, code: int, obj: dict) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), StudioHandler).serve_forever()
