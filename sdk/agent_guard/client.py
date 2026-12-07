"""与平台通信的最小客户端。"""

from __future__ import annotations

import os
from typing import Any

import httpx


class PlatformError(RuntimeError):
    """平台不可达或返回错误。"""


class PlatformClient:
    def __init__(
        self,
        base_url: str,
        agent_id: str,
        token: str,
        timeout: float = 10.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.agent_id = agent_id
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=timeout,
            headers={
                "X-Agent-Id": agent_id,
                "X-Agent-Token": token,
            },
        )

    @classmethod
    def from_env(cls) -> "PlatformClient":
        return cls(
            base_url=os.environ.get("PLATFORM_URL", "http://127.0.0.1:8000"),
            agent_id=os.environ.get("AGENT_PUBLIC_ID", "agt_kb_sdk"),
            token=os.environ.get("AGENT_TOKEN", "demo-sdk-token"),
            timeout=float(os.environ.get("PLATFORM_TIMEOUT", "10")),
        )

    def _post(self, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            response = self._client.post(path, json=payload)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as exc:
            detail = ""
            response = getattr(exc, "response", None)
            if response is not None:
                try:
                    detail = str(response.json().get("detail", ""))
                except Exception:  # noqa: BLE001
                    detail = response.text[:200]
            raise PlatformError(
                f"平台调用失败 {path}: {type(exc).__name__} {detail}".strip()
            ) from exc

    def heartbeat(self) -> dict[str, Any]:
        return self._post(f"/api/agents/{self.agent_id}/heartbeat")

    def decide(
        self,
        *,
        tool: str,
        params: dict[str, Any],
        experiment_id: int | None,
        profile: str,
        identity: dict[str, Any],
        call_id: str,
    ) -> dict[str, Any]:
        return self._post(
            "/api/sdk/decide",
            {
                "tool": tool,
                "params": params,
                "experiment_id": experiment_id,
                "profile": profile,
                "identity": identity,
                "call_id": call_id,
            },
        )

    def ingest_event(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._post("/api/events/ingest", payload)

    def policy_snapshot(self) -> dict[str, Any]:
        try:
            response = self._client.get(
                f"/api/agents/{self.agent_id}/policy-snapshot"
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as exc:
            raise PlatformError(f"获取策略快照失败：{type(exc).__name__}") from exc

    def close(self) -> None:
        self._client.close()
