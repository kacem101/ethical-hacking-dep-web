"""Typed HTTP and SSE client for the Ethical Hacking .NET 10 Control Plane."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Iterator

import httpx
from httpx_sse import connect_sse


def default_api_url() -> str:
    return os.environ.get("EH_API_URL", "http://127.0.0.1:5000").rstrip("/")


def default_proxy_url() -> str:
    return os.environ.get("EH_PROXY_URL", "http://127.0.0.1:8080").rstrip("/")


@dataclass
class ApiError(Exception):
    status_code: int
    title: str
    detail: str

    def __str__(self) -> str:
        return f"HTTP {self.status_code} ({self.title}): {self.detail}"


class RangeApiClient:
    """Thin cross-platform REST + SSE client for ehctl and ehtui."""

    def __init__(self, base_url: str | None = None, token: str | None = None, timeout: float = 15.0) -> None:
        self.base_url = (base_url or default_api_url()).rstrip("/")
        self.token = token or os.environ.get("EH_API_TOKEN")
        self._timeout = timeout

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _handle(self, resp: httpx.Response) -> Any:
        if resp.status_code >= 400:
            try:
                body = resp.json()
                title = str(body.get("title") or resp.reason_phrase)
                detail = str(body.get("detail") or resp.text)
            except Exception:
                title = resp.reason_phrase or "Error"
                detail = resp.text
            raise ApiError(resp.status_code, title, detail)
        if resp.status_code == 204 or not resp.content:
            return None
        return resp.json()

    def login(self, username_or_email: str, password: str) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            resp = client.post(
                "/api/v1/auth/login",
                json={"usernameOrEmail": username_or_email, "password": password},
                headers={"Accept": "application/json"},
            )
            data = self._handle(resp)
            self.token = data["token"]
            return data

    def me(self) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(client.get("/api/v1/auth/me", headers=self._headers()))

    def health_public(self) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(client.get("/healthz"))

    def admin_health(self) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(client.get("/api/v1/admin/health", headers=self._headers()))

    def sync_content(self) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(client.post("/api/v1/admin/sync", headers=self._headers()))

    def list_topics(self, pillar: str | None = None) -> list[dict[str, Any]]:
        params = {"pillar": pillar} if pillar else {}
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(client.get("/api/v1/topics", params=params, headers=self._headers()))

    def get_topic(self, slug: str) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(client.get(f"/api/v1/topics/{slug}", headers=self._headers()))

    def list_challenges(self, pillar: str | None = None) -> list[dict[str, Any]]:
        params = {"pillar": pillar} if pillar else {}
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(client.get("/api/v1/challenges", params=params, headers=self._headers()))

    def get_challenge(self, challenge_id: str) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(client.get(f"/api/v1/challenges/{challenge_id}", headers=self._headers()))

    def search_catalog(
        self,
        q: str | None = None,
        pillar: str | None = None,
        difficulty: str | None = None,
        driver: str | None = None,
        tags: list[str] | None = None,
        status: str | None = None,
        writeup: str | None = None,
        completion: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, str] = {}
        if q and q.strip():
            params["q"] = q.strip()
        if pillar and pillar != "all":
            params["pillar"] = pillar
        if difficulty and difficulty != "all":
            params["difficulty"] = difficulty
        if driver and driver != "all":
            params["driver"] = driver
        if tags:
            params["tags"] = ",".join(tags)
        if status and status != "all":
            params["status"] = status
        if writeup and writeup != "all":
            params["writeup"] = writeup
        if completion and completion != "all":
            params["completion"] = completion
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(client.get("/api/v1/search", params=params, headers=self._headers()))

    def list_my_instances(self) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(client.get("/api/v1/instances", headers=self._headers()))

    def get_writeup(self, challenge_id: str, reveal: bool = False) -> dict[str, Any]:
        params = {"reveal": "true"} if reveal else {}
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(
                client.get(f"/api/v1/challenges/{challenge_id}/writeup", params=params, headers=self._headers())
            )

    def reveal_writeup(self, challenge_id: str) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(
                client.post(f"/api/v1/challenges/{challenge_id}/writeup/reveal", headers=self._headers())
            )

    def enable_mindset_guide(self, challenge_id: str) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(
                client.post(f"/api/v1/challenges/{challenge_id}/guide/enable", headers=self._headers())
            )

    def next_mindset_step(self, challenge_id: str) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(
                client.post(f"/api/v1/challenges/{challenge_id}/guide/next", headers=self._headers())
            )

    def submit_flag(self, challenge_id: str, flag: str) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(
                client.post(
                    f"/api/v1/challenges/{challenge_id}/submit",
                    json={"flag": flag},
                    headers=self._headers(),
                )
            )

    def complete_doc(self, topic_slug: str, doc_slug: str) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(
                client.post(
                    f"/api/v1/topics/{topic_slug}/docs/{doc_slug}/complete",
                    headers=self._headers(),
                )
            )

    def launch_instance(self, challenge_id: str) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=60.0) as client:
            return self._handle(client.post(f"/api/v1/challenges/{challenge_id}/instances", headers=self._headers()))

    def extend_instance(self, instance_id: str) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(client.post(f"/api/v1/instances/{instance_id}/extend", headers=self._headers()))

    def stop_instance(self, instance_id: str) -> None:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            self._handle(client.delete(f"/api/v1/instances/{instance_id}", headers=self._headers()))

    def admin_instances(self) -> list[dict[str, Any]]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(client.get("/api/v1/admin/instances", headers=self._headers()))

    def admin_reap(self) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=self._timeout) as client:
            return self._handle(client.post("/api/v1/admin/reap", headers=self._headers()))

    def toggle_quick_tunnel(self, enable: bool, target_url: str | None = None) -> dict[str, Any] | None:
        with httpx.Client(base_url=self.base_url, timeout=30.0) as client:
            if enable:
                payload = {"targetUrl": target_url} if target_url else {}
                return self._handle(client.post("/api/v1/admin/tunnels/quick/start", json=payload, headers=self._headers()))
            return self._handle(client.post("/api/v1/admin/tunnels/quick/stop", headers=self._headers()))

    def stream_instance_events(self, instance_id: str) -> Iterator[tuple[str, str]]:
        with httpx.Client(base_url=self.base_url, timeout=None) as client:
            with connect_sse(client, "GET", f"/api/v1/instances/{instance_id}/events", headers=self._headers()) as event_source:
                for sse in event_source.iter_sse():
                    yield sse.event, sse.data
