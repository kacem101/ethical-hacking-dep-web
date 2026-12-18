"""Internal mock object storage holding artifacts seeded at startup."""

import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

EXPECTED_TOKEN = os.environ.get("MOCK_SESSION_TOKEN", "eh-sts-session-token-v1")
SEED_FILE = Path("/data/flag.txt")


class StorageHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        if self.path == "/_seed" and not SEED_FILE.exists():
            if self.headers.get("X-Seed-Token") != "eh-seed-once":
                self.send_response(403)
                self.end_headers()
                return
            length = int(self.headers.get("Content-Length", "0"))
            flag = self.rfile.read(length).decode("utf-8").strip()
            SEED_FILE.parent.mkdir(parents=True, exist_ok=True)
            SEED_FILE.write_text(flag, encoding="utf-8")
            self.send_response(201)
            self.end_headers()
            return
        self.send_response(404)
        self.end_headers()

    def do_GET(self) -> None:
        if self.path == "/health":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")
            return

        if self.path == "/internal-artifacts/flag.txt":
            if self.headers.get("X-Cloud-Token") != EXPECTED_TOKEN:
                self.send_response(403)
                self.end_headers()
                self.wfile.write(b"AccessDenied: valid IAM session token required")
                return
            body = SEED_FILE.read_text(encoding="utf-8") if SEED_FILE.exists() else "EH{not_seeded}"
            raw = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        self.send_response(404)
        self.end_headers()


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 9000), StorageHandler).serve_forever()
