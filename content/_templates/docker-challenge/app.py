from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def read_flag() -> str:
    flag_path = Path("/run/secrets/eh_flag")
    return flag_path.read_text(encoding="utf-8").strip() if flag_path.exists() else "EH{dev_placeholder}"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/health":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Ethical Hacking Template Challenge")


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
