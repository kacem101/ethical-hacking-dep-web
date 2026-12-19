"""Isolated Render Worker speaking HTTP/1.1 persistent connections with Jinja2."""

import json
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from jinja2 import Environment

BLOCKED = ("{{", "}}", "__", "import", "os", "subprocess", "popen", "eval", "exec", "open", "system")
JINJA_ENV = Environment(autoescape=False)
THEMES = {
    "nord": "background:#0f172a;color:#e2e8f0",
    "slate": "background:#1e293b;color:#f8fafc",
}


class RenderWorkerHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        if path == "/health":
            self._json(200, {"status": "ok"})
            return
        if path.startswith("/themes/"):
            name = path[len("/themes/") :].strip("/")
            css = THEMES.get(name)
            if not css:
                self._json(404, {"error": "Theme preset not found"})
                return
            self._json(200, {"theme": name, "css": css})
            return
        self._json(404, {"error": "Worker endpoint not found"})

    def do_POST(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(length) if length > 0 else b""
        if path != "/internal/compile":
            self._json(404, {"error": "Unknown compile endpoint"})
            return
        try:
            data = json.loads(raw_body.decode("utf-8"))
        except Exception:
            self._json(400, {"error": "Expected JSON body"})
            return
        tpl = str(data.get("tpl", ""))
        lower = tpl.lower()
        for tok in BLOCKED:
            if tok in lower:
                self._json(400, {"error": "Template rejected by AST pre-filter"})
                return
        try:
            out = JINJA_ENV.from_string(tpl).render(envName="render-worker")
            self._json(200, {"compiled": out})
        except Exception:
            self._json(400, {"error": "Template syntax failed"})

    def _json(self, code: int, obj: dict) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        if self.headers.get("Connection", "").lower() == "close":
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 9000), RenderWorkerHandler).serve_forever()
