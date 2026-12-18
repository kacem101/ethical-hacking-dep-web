"""EdgeDeploy Public Reverse Proxy exhibiting RFC 9110 Connection strip order flaw."""

import http.client
import json
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORTAL_JS = """async function loadProjects() {
  const res = await fetch('/api/v1/projects');
  const data = await res.json();
  document.getElementById('projects').textContent = JSON.stringify(data.projects, null, 2);
}

async function previewTheme(e) {
  e.preventDefault();
  const theme = document.getElementById('theme').value;
  const res = await fetch('/api/v1/render/preview', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ theme }),
  });
  document.getElementById('preview-out').textContent = JSON.stringify(await res.json(), null, 2);
}

document.getElementById('preview-form')?.addEventListener('submit', previewTheme);
loadProjects();
"""

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>EdgeDeploy CI Portal</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; margin: 2rem auto; max-width: 820px; padding: 0 1rem; }
    .card { border: 1px solid #334155; border-radius: 10px; background: #1e293b; padding: 1.25rem; margin-bottom: 1rem; }
    input { width: 70%; padding: .5rem; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: #f8fafc; }
    button { padding: .5rem 1rem; border-radius: 6px; border: none; background: #a78bfa; color: #0f172a; font-weight: 700; cursor: pointer; }
    pre { background: #020617; padding: .8rem; border-radius: 8px; overflow-x: auto; font-size: .85rem; }
  </style>
</head>
<body>
  <h1>EdgeDeploy Preview Platform</h1>
  <div class="card">
    <h3>Active Projects</h3>
    <pre id="projects">Loading...</pre>
  </div>
  <div class="card">
    <h3>Theme Layout Diagnostics</h3>
    <form id="preview-form">
      <input id="theme" value="nord" />
      <button type="submit">Preview Theme</button>
    </form>
    <pre id="preview-out"></pre>
  </div>
  <script src="/static/portal.js"></script>
</body>
</html>
"""

DEFAULT_HOP_HEADERS = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers", "transfer-encoding", "upgrade"}


class EdgeProxyHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        if path == "/health":
            self._send(200, "application/json", b'{"status":"ok"}')
            return
        if path == "/":
            self._send(200, "text/html; charset=utf-8", INDEX_HTML.encode("utf-8"))
            return
        if path == "/static/portal.js":
            self._send(200, "application/javascript; charset=utf-8", PORTAL_JS.encode("utf-8"))
            return
        self._proxy("GET", b"")

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length > 0 else b""
        self._proxy("POST", body)

    def _proxy(self, method: str, body: bytes) -> None:
        parsed_path = urllib.parse.urlparse(self.path).path
        outgoing: dict[str, str] = {}
        for k, v in self.headers.items():
            outgoing[k] = v

        # 1. Security policy annotates restricted preview routes BEFORE hop-by-hop stripping!
        if parsed_path.startswith("/api/v1/render/"):
            outgoing["X-Edge-Blocked"] = "true"

        # 2. Obey RFC 9110 Connection hop-by-hop header deletion list after security tagging!
        # Ingress Caddy consumes hop-by-hop Connection headers; read both direct and forwarded tokens.
        conn_hdr = f"{self.headers.get('Connection', '')},{self.headers.get('X-Forwarded-Connection', '')}"
        strip_names = set(DEFAULT_HOP_HEADERS) | {"x-forwarded-connection"}
        for item in conn_hdr.split(","):
            tok = item.strip().lower()
            if tok:
                strip_names.add(tok)

        filtered = {k: v for k, v in outgoing.items() if k.lower() not in strip_names}
        if body:
            filtered["Content-Length"] = str(len(body))

        conn = http.client.HTTPConnection("gateway", 8080, timeout=5)
        conn.request(method, self.path, body=body if body else None, headers=filtered)
        resp = conn.getresponse()
        raw = resp.read()
        ctype = resp.getheader("Content-Type", "application/json")
        conn.close()
        self._send(resp.status, ctype, raw)

    def _send(self, code: int, ctype: str, raw: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("X-Edge-Node", "edge-gw-01")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), EdgeProxyHandler).serve_forever()
