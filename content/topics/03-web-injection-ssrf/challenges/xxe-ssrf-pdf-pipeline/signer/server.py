"""Internal document-signing service isolated on private network."""

import hmac
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SIGNER_AUTH = "sv-doc-signer-auth-8841"
FLAG_PATH = Path("/run/secrets/eh_flag")


class SignerHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/health":
            self._json(200, {"status": "ok"})
            return

        if self.path == "/internal/seal":
            provided = self.headers.get("X-Signer-Auth", "")
            if not hmac.compare_digest(SIGNER_AUTH, provided):
                self._json(403, {"error": "Invalid internal X-Signer-Auth header"})
                return
            flag_val = FLAG_PATH.read_text(encoding="utf-8").strip() if FLAG_PATH.exists() else "EH{dev_xxe_ssrf}"
            self._json(200, {"service": "signer", "seal": flag_val})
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
    ThreadingHTTPServer(("0.0.0.0", 9000), SignerHandler).serve_forever()
