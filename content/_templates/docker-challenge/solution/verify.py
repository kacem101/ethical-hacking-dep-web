import os
import urllib.request


def verify() -> None:
    proxy_url = os.environ.get("EH_PROXY_URL", "http://127.0.0.1:8080")
    lab_host = os.environ.get("EH_LAB_HOST", "template.labs.localhost")
    req = urllib.request.Request(f"{proxy_url}/health", headers={"Host": lab_host})
    with urllib.request.urlopen(req, timeout=5) as resp:
        assert resp.status == 200


if __name__ == "__main__":
    verify()
