"""Simulated Cloud Instance Metadata Service (http://imds.internal)."""

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer


ROLE_NAME = os.environ.get("MOCK_IAM_ROLE", "web-app-s3-reader")
ACCESS_KEY = os.environ.get("MOCK_ACCESS_KEY", "ASIA_EH_MOCK_991827")
SECRET_KEY = os.environ.get("MOCK_SECRET_KEY", "eh-mock-secret-key-for-s3-bucket")
TOKEN = os.environ.get("MOCK_SESSION_TOKEN", "eh-sts-session-token-v1")


class ImdsHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/health":
            self._json(200, {"status": "ok"})
            return
        if self.path == "/":
            self._text(200, "latest/\n")
            return
        if self.path in ("/latest", "/latest/"):
            self._text(200, "meta-data/\n")
            return
        if self.path in ("/latest/meta-data", "/latest/meta-data/"):
            self._text(200, "ami-id\nhostname\niam/\n")
            return
        if self.path in ("/latest/meta-data/iam", "/latest/meta-data/iam/"):
            self._text(200, "security-credentials/\n")
            return
        if self.path in ("/latest/meta-data/iam/security-credentials", "/latest/meta-data/iam/security-credentials/"):
            self._text(200, f"{ROLE_NAME}\n")
            return
        if self.path == f"/latest/meta-data/iam/security-credentials/{ROLE_NAME}":
            self._json(
                200,
                {
                    "Code": "Success",
                    "Type": "AWS-HMAC",
                    "AccessKeyId": ACCESS_KEY,
                    "SecretAccessKey": SECRET_KEY,
                    "Token": TOKEN,
                    "StorageEndpoint": "http://storage:9000",
                    "Bucket": "internal-artifacts",
                },
            )
            return
        self._json(404, {"error": "IMDS path not found"})

    def _text(self, code: int, body: str) -> None:
        raw = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _json(self, code: int, obj: dict) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    port = int(os.environ.get("IMDS_PORT", "80"))
    HTTPServer(("0.0.0.0", port), ImdsHandler).serve_forever()
