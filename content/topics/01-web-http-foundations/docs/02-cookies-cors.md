---
title: Cookies, SOP & CORS Cheatsheet
order: 2
read_time_minutes: 5
difficulty: beginner
authors:
  - Ethical Hacking Dept
---

# Cookies, Same-Origin Policy & CORS

- **HttpOnly:** Blocks `document.cookie` JavaScript access (essential for JWT/session cookies).
- **SameSite=Lax / Strict:** Mitigates CSRF on state-changing requests.
- **CORS Pitfall:** Never reflect arbitrary `Origin` headers alongside `Access-Control-Allow-Credentials: true` or trust `null` origin.
