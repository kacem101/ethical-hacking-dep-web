import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer


class ProxyHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/health":
            self._send(200, b"ok")
            return

        # Flawed DMZ ACL: checks prefix without normalizing '..;/' matrix parameters.
        if self.path.startswith("/internal") or "/../" in self.path:
            self._send(403, b"DMZ Edge Policy: /internal routes blocked from external edge.")
            return

        try:
            with urllib.request.urlopen(f"http://internal-api:9000{self.path}", timeout=4) as resp:
                self._send(resp.status, resp.read())
        except Exception as exc:
            self._send(502, f"Upstream error: {exc}".encode("utf-8"))

    def _send(self, code: int, body: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), ProxyHandler).serve_forever()
