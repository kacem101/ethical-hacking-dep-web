import base64
import concurrent.futures
import hashlib
import json
import os
import random
import secrets
import time
import urllib.error
import urllib.request


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _int_b64u(val: int) -> str:
    size = max(1, (val.bit_length() + 7) // 8)
    return _b64u(val.to_bytes(size, "big"))


def _is_probable_prime(n: int) -> bool:
    if n < 2:
        return False
    for p in (3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n == p:
            return True
        if n % p == 0:
            return False
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for _ in range(16):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def _gen_rsa_1024() -> tuple[int, int, int]:
    e = 65537
    while True:
        p = secrets.randbits(512) | (1 << 511) | 1
        if _is_probable_prime(p):
            break
    while True:
        q = secrets.randbits(512) | (1 << 511) | 1
        if q != p and _is_probable_prime(q):
            break
    n = p * q
    phi = (p - 1) * (q - 1)
    d = pow(e, -1, phi)
    return n, e, d


def _sign_rs256(header: dict, payload: dict, n: int, d: int) -> str:
    signing_input = f"{_b64u(json.dumps(header, separators=(',', ':')).encode())}.{_b64u(json.dumps(payload, separators=(',', ':')).encode())}"
    digest = hashlib.sha256(signing_input.encode("ascii")).digest()
    asn1_prefix = bytes.fromhex("3031300d060960864801650304020105000420")
    t = asn1_prefix + digest
    k = (n.bit_length() + 7) // 8
    ps = b"\xff" * (k - len(t) - 3)
    em = b"\x00\x01" + ps + b"\x00" + t
    sig_int = pow(int.from_bytes(em, "big"), d, n)
    sig_bytes = sig_int.to_bytes(k, "big")
    return f"{signing_input}.{_b64u(sig_bytes)}"


def _post(proxy_url: str, lab_host: str, path: str, payload: dict | None = None, headers: dict | None = None) -> tuple[int, dict]:
    hdrs = {"Host": lab_host}
    if headers:
        hdrs.update(headers)
    data = b""
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{proxy_url}{path}", data=data, headers=hdrs, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as he:
        return he.code, json.loads(he.read().decode("utf-8"))


def verify() -> None:
    proxy_url = os.environ.get("EH_PROXY_URL", "http://127.0.0.1:8080")
    lab_host = os.environ.get("EH_LAB_HOST", "oauth-race.labs.localhost")

    n, e, d = _gen_rsa_1024()
    pub_jwk = {"kty": "RSA", "kid": "qa-k1", "use": "sig", "alg": "RS256", "n": _int_b64u(n), "e": _int_b64u(e)}

    sc, snip = _post(proxy_url, lab_host, "/api/snippets", {"title": "jwks", "payload": {"keys": [pub_jwk]}})
    assert sc == 201
    jku_url = f"http://store-web:8080{snip['url']}?iss=idp"

    sub = f"qa_vip_{random.randint(1000, 99999)}"
    now = int(time.time())
    token = _sign_rs256(
        {"alg": "RS256", "typ": "JWT", "kid": "qa-k1", "jku": jku_url},
        {"iss": "http://idp:9000", "sub": sub, "tier": "vip_member", "iat": now, "exp": now + 3600},
        n,
        d,
    )
    cb_code, cb_data = _post(proxy_url, lab_host, "/api/sso/callback", {"id_token": token})
    assert cb_code == 200, cb_data
    sess_hdr = {"Authorization": f"Bearer {cb_data['sessionToken']}"}

    def redeem_once(_: int) -> int:
        c, _ = _post(proxy_url, lab_host, "/api/coupons/claim", {"code": "WELCOME25"}, headers=sess_hdr)
        return c

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        codes = list(pool.map(redeem_once, range(10)))
    assert codes.count(200) >= 4

    uc, vault_data = _post(proxy_url, lab_host, "/api/vault/unlock", headers=sess_hdr)
    assert uc == 200, vault_data
    assert "EH{" in vault_data["licenseKey"]


if __name__ == "__main__":
    verify()
