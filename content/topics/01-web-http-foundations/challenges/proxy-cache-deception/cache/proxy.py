"""Edge CDN proxy caching responses strictly by static path extensions."""

import http.client
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CACHE_LOCK = threading.Lock()
CACHE_TTL_SECONDS = 30.0
CACHE: dict[str, tuple[int, str, bytes, float]] = {}
STATIC_EXTS = (".css", ".js", ".png", ".svg", ".ico")


class CacheProxyHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/health":
            self._reply(200, "application/json", b'{"status":"ok"}', "BYPASS")
            return

        if parsed.path.startswith("/_ops/"):
            self._reply(403, "application/json", b'{"error":"Internal route blocked at edge"}', "BYPASS")
            return

        cacheable = parsed.path.lower().endswith(STATIC_EXTS)
        cache_key = parsed.path

        if cacheable:
            with CACHE_LOCK:
                entry = CACHE.get(cache_key)
                if entry and (time.time() - entry[3]) < CACHE_TTL_SECONDS:
                    age = int(time.time() - entry[3])
                    self._reply(entry[0], entry[1], entry[2], "HIT", age=age)
                    return

        status, ctype, raw, set_cookie = self._forward("GET", self.path, None)
        if cacheable and status == 200:
            with CACHE_LOCK:
                CACHE[cache_key] = (status, ctype, raw, time.time())
            self._reply(status, ctype, raw, "MISS", set_cookie=set_cookie)
        else:
            self._reply(status, ctype, raw, "BYPASS", set_cookie=set_cookie)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length > 0 else b""
        status, ctype, raw, set_cookie = self._forward("POST", self.path, body)
        self._reply(status, ctype, raw, "BYPASS", set_cookie=set_cookie)

    def _forward(self, method: str, path: str, body: bytes | None) -> tuple[int, str, bytes, str | None]:
        conn = http.client.HTTPConnection("origin", 8080, timeout=5)
        fwd_headers = {}
        for k in ("Cookie", "Content-Type", "X-Admin-Key"):
            v = self.headers.get(k)
            if v:
                fwd_headers[k] = v
        if body is not None:
            fwd_headers["Content-Length"] = str(len(body))
        conn.request(method, path, body=body, headers=fwd_headers)
        resp = conn.getresponse()
        raw = resp.read()
        ctype = resp.getheader("Content-Type", "application/octet-stream")
        set_cookie = resp.getheader("Set-Cookie")
        conn.close()
        return resp.status, ctype, raw, set_cookie

    def _reply(self, status: int, ctype: str, raw: bytes, x_cache: str, age: int = 0, set_cookie: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("X-Cache", x_cache)
        if x_cache in ("HIT", "MISS"):
            self.send_header("Age", str(age))
        if set_cookie:
            self.send_header("Set-Cookie", set_cookie)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), CacheProxyHandler).serve_forever()
