"""Internal API Gateway interpolating themeId directly onto HTTP/1.1 worker socket."""

import json
import socket
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROJECTS = [
    {"id": "proj-web", "name": "EdgeDeploy Portal", "defaultTheme": "nord"},
    {"id": "proj-docs", "name": "Developer Docs Engine", "defaultTheme": "slate"},
]


class GatewayHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        if path == "/health":
            self._json(200, {"status": "ok"})
            return
        if path == "/api/v1/projects":
            self._json(200, {"projects": PROJECTS, "renderPreviewPath": "/api/v1/render/preview"})
            return
        self._json(404, {"error": "Gateway route not found"})

    def do_POST(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        if path != "/api/v1/render/preview":
            self._json(404, {"error": "Gateway route not found"})
            return

        if self.headers.get("X-Edge-Blocked", "").lower() == "true":
            self._json(403, {"error": "Blocked by edge restriction header (X-Edge-Blocked)"})
            return

        length = int(self.headers.get("Content-Length", "0"))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            self._json(400, {"error": "Invalid JSON"})
            return

        theme = str(body.get("theme", "nord"))
        # Raw HTTP/1.1 socket request without escaping CR/LF in theme identifier!
        wire_req = (
            f"GET /themes/{theme} HTTP/1.1\r\n"
            "Host: render-worker:9000\r\n"
            "Connection: close\r\n"
            "\r\n"
        ).encode("utf-8", errors="replace")

        try:
            with socket.create_connection(("render-worker", 9000), timeout=4) as sock:
                sock.sendall(wire_req)
                chunks: list[bytes] = []
                while True:
                    chunk = sock.recv(4096)
                    if not chunk:
                        break
                    chunks.append(chunk)
            raw_resp = b"".join(chunks).decode("utf-8", errors="replace")
            self._json(200, {"workerWireResponse": raw_resp})
        except Exception as exc:
            self._json(502, {"error": f"Worker connection failed: {exc}"})

    def _json(self, code: int, obj: dict) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), GatewayHandler).serve_forever()
