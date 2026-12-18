# XML Receipt Importer & Internal Signer Pivot — Walkthrough

## Vulnerability Mechanics
1. `POST /api/receipts/import` parses uploaded XML using `lxml.etree.XMLParser(resolve_entities=True, load_dtd=True)`, allowing DTD external entities (`SYSTEM "file:///app/config.json"`) to disclose `signerEndpoint`, `signerAuthHeader`, and `signerAuthValue`.
2. `POST /api/webhooks/ping` blocks direct requests whose initial `urlparse(url).hostname` equals `localhost`, `127.0.0.1`, `::1`, `0.0.0.0`, or `signer`, yet `urllib.request.urlopen` automatically follows HTTP `302` redirects without re-checking the redirected host.
3. The portal's `/api/redirect?to=...` endpoint allows redirecting via `http://portal:8080/api/redirect?to=http://signer:9000/internal/seal` while forwarding caller-supplied headers (`X-Signer-Auth`).

## Exploitation Steps
1. Submit an XML document referencing `<!ENTITY cfg SYSTEM "file:///app/config.json">` to `/api/receipts/import` to extract the internal signer URL and `X-Signer-Auth` token.
2. Call `POST /api/webhooks/ping` with `url = "http://portal:8080/api/redirect?to=" + urlencoded("http://signer:9000/internal/seal")` and `headers = {"X-Signer-Auth": "sv-doc-signer-auth-8841"}` to read the flag from `signer`.

## Remediation
- Parse XML safely using `defusedxml` or `XMLParser(resolve_entities=False, no_network=True, dtd_validation=False)`.
- Disable HTTP auto-redirects on outbound SSRF-prone clients and validate resolved socket IP addresses at connection time.
