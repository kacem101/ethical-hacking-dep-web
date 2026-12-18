import os
import urllib.request


def verify() -> None:
    proxy_url = os.environ.get("EH_PROXY_URL", "http://127.0.0.1:8080")
    lab_host = os.environ.get("EH_LAB_HOST", "dmz-pivot.labs.localhost")
    req = urllib.request.Request(
        f"{proxy_url}/public/..;/internal/secret",
        headers={"Host": lab_host},
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        body = resp.read().decode("utf-8")
        assert resp.status == 200
        assert "EH{" in body


if __name__ == "__main__":
    verify()
