import hashlib
import json
import os
import random
import urllib.request


def _req(proxy_url: str, lab_host: str, path: str, method: str = "GET", payload: dict | None = None, headers: dict | None = None) -> dict:
    hdrs = {"Host": lab_host}
    if headers:
        hdrs.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{proxy_url}{path}", data=data, headers=hdrs, method=method)
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


def verify() -> None:
    proxy_url = os.environ.get("EH_PROXY_URL", "http://127.0.0.1:8080")
    lab_host = os.environ.get("EH_LAB_HOST", "mass-assign.labs.localhost")
    uname = f"qa_tv_{random.randint(1000, 99999)}"

    reg = _req(proxy_url, lab_host, "/api/v2/auth/register", "POST", {"username": uname, "password": "QaPassword1!"})
    tok = reg["token"]

    patched = _req(
        proxy_url,
        lab_host,
        "/api/v2/profile",
        "PATCH",
        {"scopes": ["org:read", "org:export"]},
        {"Authorization": f"Bearer {tok}"},
    )
    assert "org:export" in patched["scopes"]

    sig = hashlib.sha256(b"tv:security-ops:export-v2").hexdigest()
    exported = _req(
        proxy_url,
        lab_host,
        "/api/v2/orgs/security-ops/export",
        "GET",
        headers={"Authorization": f"Bearer {tok}", "X-Export-Sig": sig},
    )
    assert "EH{" in exported["complianceArtifact"]


if __name__ == "__main__":
    verify()
