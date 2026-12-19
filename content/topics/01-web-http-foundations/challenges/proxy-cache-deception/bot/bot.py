"""Simulated Ops Reviewer Bot visiting reported paths via cdn-cache."""

import json
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class BotHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/health":
            self._json(200, {"status": "ok"})
            return
        self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if self.path != "/review":
            self._json(404, {"error": "Not found"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            self._json(400, {"error": "Invalid JSON"})
            return

        rel_path = str(body.get("path", "/"))
        if not rel_path.startswith("/"):
            self._json(400, {"error": "Relative path required"})
            return

        try:
            with urllib.request.urlopen("http://origin:8080/_ops/session", timeout=3) as sresp:
                sess = json.loads(sresp.read().decode("utf-8"))
            req = urllib.request.Request(
                f"http://cdn-cache:8080{rel_path}",
                headers={"Cookie": sess["cookie"]},
            )
            with urllib.request.urlopen(req, timeout=4) as vresp:
                vresp.read()
                self._json(200, {"status": vresp.status})
        except urllib.error.HTTPError as he:
            self._json(200, {"status": he.code})
        except Exception as exc:
            self._json(502, {"error": str(exc)})

    def _json(self, code: int, obj: dict) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 9000), BotHandler).serve_forever()
