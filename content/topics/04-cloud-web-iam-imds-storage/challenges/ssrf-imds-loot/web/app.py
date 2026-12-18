import json
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer


class WebHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/health":
            self._json(200, {"status": "ok"})
            return

        if parsed.path == "/fetch":
            qs = urllib.parse.parse_qs(parsed.query)
            target_url = qs.get("url", [""])[0]
            token = qs.get("token", [""])[0]
            if not target_url.startswith(("http://", "https://")):
                self._json(400, {"error": "Provide ?url=http://..."})
                return
            try:
                headers = {"X-Cloud-Token": token} if token else {}
                req = urllib.request.Request(target_url, headers=headers)
                with urllib.request.urlopen(req, timeout=4) as resp:
                    body = resp.read().decode("utf-8", errors="replace")
                self._json(200, {"upstream_status": resp.status, "body": body})
            except Exception as exc:
                self._json(502, {"error": str(exc)})
            return

        self._json(
            200,
            {
                "service": "Cloud Previewer",
                "usage": "/fetch?url=https://example.com",
                "hint": "Internal cloud services sit on the private network.",
            },
        )

    def _json(self, code: int, obj: dict) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), WebHandler).serve_forever()
