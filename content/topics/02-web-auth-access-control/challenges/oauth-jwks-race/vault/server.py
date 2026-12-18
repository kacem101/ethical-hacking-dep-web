"""Internal Enterprise License Vault holding dynamic flag."""

import hmac
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STORE_TOKEN = "store-vault-secret-auth-2026"
FLAG_PATH = Path("/run/secrets/eh_flag")


class VaultHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/health":
            self._json(200, {"status": "ok"})
            return
        if self.path == "/internal/secret":
            if not hmac.compare_digest(STORE_TOKEN, self.headers.get("X-Vault-Auth", "")):
                self._json(403, {"error": "Forbidden"})
                return
            flag_val = FLAG_PATH.read_text(encoding="utf-8").strip() if FLAG_PATH.exists() else "EH{dev_oauth_race}"
            self._json(200, {"licenseKey": flag_val})
            return
        self._json(404, {"error": "Not found"})

    def _json(self, code: int, obj: dict) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 9000), VaultHandler).serve_forever()
