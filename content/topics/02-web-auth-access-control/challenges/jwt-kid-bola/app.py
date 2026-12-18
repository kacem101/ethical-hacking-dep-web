import base64
import hashlib
import hmac
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64u(txt: str) -> bytes:
    pad = "=" * (-len(txt) % 4)
    return base64.urlsafe_b64decode(txt + pad)


def sign_jwt(header: dict, payload: dict, key: bytes) -> str:
    h = _b64u(json.dumps(header, separators=(",", ":")).encode())
    p = _b64u(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(key, f"{h}.{p}".encode(), hashlib.sha256).digest()
    return f"{h}.{p}.{_b64u(sig)}"


def verify_jwt(token: str) -> dict | None:
    parts = token.split(".")
    if len(parts) != 3:
        return None
    header = json.loads(_unb64u(parts[0]))
    payload = json.loads(_unb64u(parts[1]))
    kid = header.get("kid", "default.key")
    key_path = Path("/app/keys") / kid
    key_bytes = key_path.read_bytes()
    expected = hmac.new(key_bytes, f"{parts[0]}.{parts[1]}".encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(expected, _unb64u(parts[2])):
        return None
    return payload


def read_flag() -> str:
    p = Path("/run/secrets/eh_flag")
    return p.read_text(encoding="utf-8").strip() if p.exists() else "EH{dev_jwt_flag}"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/health":
            self._json(200, {"status": "ok"})
            return

        if self.path == "/token":
            tok = sign_jwt(
                {"alg": "HS256", "typ": "JWT", "kid": "default.key"},
                {"sub": "1002", "user": "guest", "role": "member"},
                Path("/app/keys/default.key").read_bytes(),
            )
            self._json(200, {"token": tok})
            return

        if self.path.startswith("/vault/"):
            auth = self.headers.get("Authorization", "")
            if not auth.startswith("Bearer "):
                self._json(401, {"error": "Missing Bearer token; fetch one at /token"})
                return
            try:
                claims = verify_jwt(auth[7:].strip())
            except Exception as exc:
                self._json(401, {"error": f"Invalid JWT: {exc}"})
                return
            if not claims:
                self._json(401, {"error": "Signature mismatch"})
                return

            vault_id = self.path.split("/vault/", 1)[1].strip("/")
            if vault_id == "1002":
                self._json(200, {"owner": "guest", "note": "Nothing secret here."})
                return
            if vault_id == "1001" and claims.get("role") == "admin":
                self._json(200, {"owner": "admin", "flag": read_flag()})
                return
            self._json(403, {"error": "Admin role required for vault 1001"})
            return

        self._json(200, {"message": "JWT Kid Lab", "endpoints": ["/token", "/vault/1002", "/vault/1001"]})

    def _json(self, code: int, body: dict) -> None:
        raw = json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
