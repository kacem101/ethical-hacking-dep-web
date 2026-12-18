import posixpath
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def read_flag() -> str:
    p = Path("/run/secrets/eh_flag")
    return p.read_text(encoding="utf-8").strip() if p.exists() else "EH{dev_net_pivot}"


def normalize_matrix_path(raw_path: str) -> str:
    path_only = urllib.parse.urlsplit(raw_path).path.lstrip("/")
    segments = [seg.split(";")[0] for seg in path_only.split("/")]
    return posixpath.normpath("/" + "/".join(segments))


class InternalHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        norm = normalize_matrix_path(self.path)
        if norm == "/internal/secret":
            self._send(200, f"Internal Microservice Flag: {read_flag()}")
            return
        self._send(200, f"DMZ Proxy Target Reached (normalized path: {norm}). Try reaching /internal/secret.")

    def _send(self, code: int, body: str) -> None:
        raw = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 9000), InternalHandler).serve_forever()
