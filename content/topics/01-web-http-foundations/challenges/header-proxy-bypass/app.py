from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def read_flag() -> str:
    p = Path("/run/secrets/eh_flag")
    return p.read_text(encoding="utf-8").strip() if p.exists() else "EH{dev_local_flag}"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        effective_path = self.headers.get("X-Original-URL") or self.path
        if effective_path == "/health":
            self._send(200, "ok")
            return

        if effective_path == "/admin/flag":
            if self.path.startswith("/admin"):
                self._send(403, "Blocked by perimeter proxy: /admin path denied directly.")
                return
            xff = self.headers.get("X-Forwarded-For", "")
            if xff.split(",")[0].strip() != "127.0.0.1":
                self._send(403, "Access denied: admin diagnostics require localhost X-Forwarded-For.")
                return
            self._send(200, f"Admin Diagnostics Flag: {read_flag()}")
            return

        self._send(
            200,
            "Ethical Hacking Lab 01 — Header Proxy Bypass\n"
            "Perimeter blocks /admin directly; app uses X-Original-URL and X-Forwarded-For.\n",
        )

    def _send(self, code: int, body: str) -> None:
        raw = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
