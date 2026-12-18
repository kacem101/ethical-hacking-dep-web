# Gateway Hop-by-Hop Strip & HTTP Desync Chain — Walkthrough

## Vulnerability Mechanics
1. `edge-proxy` injects `X-Edge-Blocked: true` for `/api/v1/render/*` routes *before* removing headers listed in the caller's RFC 9110 `Connection` header. Sending `Connection: close, X-Edge-Blocked` makes `edge-proxy` strip its own security tag before forwarding to `gateway`.
2. `gateway` passes `theme` unescaped directly into an HTTP/1.1 request line targeting `render-worker:9000` (`GET /themes/{theme} HTTP/1.1`). Injecting `\r\n` smuggles a pipelined second `POST /internal/compile HTTP/1.1` request on the keep-alive socket (`render-worker` uses `protocol_version = "HTTP/1.1"`).
3. `render-worker` passes `POST /internal/compile`'s `tpl` through a naive substring filter (`{{`, `}}`, `__`, `import`, `open`, ...) before invoking Jinja2 `Environment().from_string(tpl)`.

## Exploitation Steps
1. Bypass `edge-proxy` with `Connection: close, X-Edge-Blocked`.
2. In `theme`, terminate the first `GET /themes/nord HTTP/1.1` request (`Connection: keep-alive`) and pipeline `POST /internal/compile` containing the Jinja2 filter-bypass payload reading `/run/secrets/eh_flag` with `Connection: close`.

## Remediation
- Strip caller-controlled hop-by-hop `Connection` headers *before* attaching internal proxy authorization headers.
- Use structured HTTP clients (`http.client` / `httpx`) with strict path encoding rejecting `\r` and `\n`, and never pass untrusted input into `jinja2.Environment.from_string()`.
