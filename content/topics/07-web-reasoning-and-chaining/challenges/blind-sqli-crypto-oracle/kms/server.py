"""Isolated KMS Signer Microservice holding the dynamic lab secret."""

import hmac
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

KMS_AUTH = "kms-bridge-secret-v9"
FLAG_PATH = Path("/run/secrets/eh_flag")


class KmsHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/health":
            self._json(200, {"status": "ok"})
            return
        if self.path == "/internal/kms/export":
            if not hmac.compare_digest(KMS_AUTH, self.headers.get("X-Kms-Internal", "")):
                self._json(403, {"error": "Internal KMS authentication required"})
                return
            flag_val = FLAG_PATH.read_text(encoding="utf-8").strip() if FLAG_PATH.exists() else "EH{dev_crypto_oracle}"
            self._json(200, {"kmsStatus": "exported", "secret": flag_val})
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
    ThreadingHTTPServer(("0.0.0.0", 9000), KmsHandler).serve_forever()
