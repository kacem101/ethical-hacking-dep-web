"""Internal OIDC / JWKS Identity Provider issuing standard guest tokens."""

import json
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

PRIV_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PUB_JWK = jwt.algorithms.RSAAlgorithm.to_jwk(PRIV_KEY.public_key(), as_dict=True)
PUB_JWK["kid"] = "idp-k1"
PUB_JWK["use"] = "sig"
PUB_JWK["alg"] = "RS256"


class IdpHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/health":
            self._json(200, {"status": "ok"})
            return

        if parsed.path == "/.well-known/openid-configuration":
            self._json(
                200,
                {
                    "issuer": "http://idp:9000",
                    "jwks_uri": "http://idp:9000/.well-known/jwks.json",
                    "token_endpoint": "http://idp:9000/token",
                },
            )
            return

        if parsed.path == "/.well-known/jwks.json":
            self._json(200, {"keys": [PUB_JWK]})
            return

        if parsed.path == "/token":
            qs = urllib.parse.parse_qs(parsed.query)
            sub = qs.get("sub", ["guest"])[0]
            now = int(time.time())
            tok = jwt.encode(
                {"iss": "http://idp:9000", "sub": sub, "tier": "standard", "iat": now, "exp": now + 3600},
                PRIV_KEY,
                algorithm="RS256",
                headers={"kid": "idp-k1", "jku": "http://idp:9000/.well-known/jwks.json"},
            )
            self._json(200, {"id_token": tok})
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
    ThreadingHTTPServer(("0.0.0.0", 9000), IdpHandler).serve_forever()
