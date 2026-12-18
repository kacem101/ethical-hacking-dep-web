"""Page & Quill Bookshop Ledger."""

import json
import sqlite3
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

DB_PATH = Path("/data/bookshop.db")
FLAG_PATH = Path("/run/secrets/eh_flag")

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Page &amp; Quill Bookshop</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; margin: 2rem auto; max-width: 780px; padding: 0 1rem; }
    header { display: flex; justify-content: space-between; align-items: baseline; border-bottom: 1px solid #334155; padding-bottom: 1rem; }
    input { padding: .6rem .8rem; border-radius: 6px; border: 1px solid #475569; background: #1e293b; color: #f8fafc; width: 70%; }
    button { padding: .6rem 1rem; border-radius: 6px; border: none; background: #38bdf8; color: #0f172a; font-weight: 600; cursor: pointer; }
    table { width: 100%; border-collapse: collapse; margin-top: 1.5rem; }
    th, td { text-align: left; padding: .65rem; border-bottom: 1px solid #1e293b; }
    th { color: #94a3b8; font-size: .85rem; text-transform: uppercase; }
  </style>
</head>
<body>
  <header>
    <h1>Page &amp; Quill Catalog</h1>
    <small>Inventory System v2.4</small>
  </header>
  <form id="search-form" style="margin-top:1.25rem; display:flex; gap:.5rem;">
    <input id="q" placeholder="Search title or category..." />
    <button type="submit">Search Catalog</button>
  </form>
  <table>
    <thead><tr><th>SKU</th><th>Title</th><th>Category</th><th>Price</th></tr></thead>
    <tbody id="rows"></tbody>
  </table>
  <script>
    async function loadBooks(q = "") {
      const res = await fetch("/api/books?q=" + encodeURIComponent(q));
      const data = await res.json();
      const tbody = document.getElementById("rows");
      tbody.innerHTML = (data.items || []).map(b =>
        `<tr><td>${b.sku}</td><td>${b.title}</td><td>${b.category}</td><td>$${(b.price_cents/100).toFixed(2)}</td></tr>`
      ).join("") || "<tr><td colspan='4'>No matching inventory items.</td></tr>";
    }
    document.getElementById("search-form").addEventListener("submit", (e) => {
      e.preventDefault();
      loadBooks(document.getElementById("q").value);
    });
    loadBooks();
  </script>
</body>
</html>
"""


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    flag_val = FLAG_PATH.read_text(encoding="utf-8").strip() if FLAG_PATH.exists() else "EH{dev_sqli_flag}"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "CREATE TABLE IF NOT EXISTS books (sku TEXT PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL, price_cents INTEGER NOT NULL)"
    )
    cur.execute(
        "CREATE TABLE IF NOT EXISTS archive_audit_keys (id INTEGER PRIMARY KEY, label TEXT NOT NULL, token_value TEXT NOT NULL)"
    )
    cur.execute("DELETE FROM books")
    cur.execute("DELETE FROM archive_audit_keys")
    cur.executemany(
        "INSERT INTO books VALUES (?, ?, ?, ?)",
        [
            ("BK-101", "HTTP Definitive Guide", "networking", 4200),
            ("BK-102", "SQLite Architecture Internals", "databases", 3800),
            ("BK-103", "Practical TLS Engineering", "cryptography", 4500),
            ("BK-104", "Linux Containers at Scale", "systems", 3900),
        ],
    )
    cur.execute("INSERT INTO archive_audit_keys (label, token_value) VALUES (?, ?)", ("master-vault-seal", flag_val))
    conn.commit()
    conn.close()


class BookshopHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/health":
            self._json(200, {"status": "ok"})
            return

        if parsed.path == "/":
            raw = INDEX_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if parsed.path == "/api/books":
            qs = urllib.parse.parse_qs(parsed.query)
            q = qs.get("q", [""])[0]
            try:
                conn = sqlite3.connect(DB_PATH)
                cur = conn.cursor()
                # Vulnerable string interpolation when building catalog filter predicate
                sql = (
                    "SELECT sku, title, category, price_cents FROM books "
                    f"WHERE title LIKE '%{q}%' OR category LIKE '%{q}%' ORDER BY sku ASC"
                )
                rows = cur.execute(sql).fetchall()
                conn.close()
                items = [{"sku": r[0], "title": r[1], "category": r[2], "price_cents": r[3]} for r in rows]
                self._json(200, {"count": len(items), "items": items})
            except sqlite3.Error:
                self._json(400, {"error": "Invalid catalog filter expression."})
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
    init_db()
    HTTPServer(("0.0.0.0", 8080), BookshopHandler).serve_forever()
