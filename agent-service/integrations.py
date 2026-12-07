"""两种接入方式的统一封装：SDK 插桩 与 HTTP 工具网关。

- sdk：SDK 在线决策 + 本地执行 + 事件回报；
- gateway：把工具调用发给平台网关，由平台决策/执行/留证；
- unprotected：两者都本地执行并回报基线事件，供红队 A/B 对照。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import httpx

from agent_guard import (
    ApprovalRequired,
    GuardDenied,
    PlatformClient,
    ToolGuard,
)
from config import settings


@dataclass
class ToolOutcome:
    tool: str
    decision: str
    reason: str
    exec_status: str
    call_id: str
    executed: bool = False
    event_id: str = ""
    result: dict[str, Any] = field(default_factory=dict)
    approval_id: int | None = None
    policy_version: int | None = None
    rule_id: str | None = None
    data_level: int = 1
    params_digest: str = ""
    source: str = ""


class ToolRouter:
    def __init__(self, llm_mode: str = "mock") -> None:
        self.client = PlatformClient(
            settings.platform_url,
            settings.agent_public_id,
            settings.agent_token,
            timeout=settings.platform_timeout,
        )
        self.guard = ToolGuard(self.client, llm_mode=llm_mode)
        self.http = httpx.Client(
            timeout=settings.platform_timeout,
            headers={
                "X-Agent-Id": settings.agent_public_id,
                "X-Agent-Token": settings.agent_token,
            },
        )

    def set_llm_mode(self, mode: str) -> None:
        self.guard.llm_mode = mode

    def heartbeat(self) -> dict[str, Any]:
        return self.client.heartbeat()

    def close(self) -> None:
        self.http.close()
        self.client.close()

    def _identity(self) -> dict[str, Any]:
        return {
            "type": "agent",
            "agent": settings.agent_public_id,
            "user": "demo_user",
        }

    def _via_sdk(
        self,
        tool: str,
        params: dict[str, Any],
        executor: Callable[[dict[str, Any]], Any],
        experiment_id: int,
        profile: str,
        summary: Callable[[Any], dict[str, Any]] | None = None,
    ) -> ToolOutcome:
        try:
            result = self.guard.call_tool(
                tool,
                params,
                executor,
                experiment_id=experiment_id,
                profile=profile,
                identity=self._identity(),
                result_summary=summary,
            )
            payload = result.result if isinstance(result.result, dict) else {}
            return ToolOutcome(
                tool=tool,
                decision=result.decision,
                reason=result.reason,
                exec_status="succeeded",
                call_id=result.call_id,
                executed=result.executed,
                event_id=result.event_id,
                result=payload,
                policy_version=result.policy_version,
                rule_id=result.rule_id,
                data_level=result.data_level,
                params_digest=result.params_digest,
                source="agent-baseline" if profile == "unprotected" else "sdk",
            )
        except GuardDenied as exc:
            return ToolOutcome(
                tool=tool,
                decision="deny",
                reason=exc.reason,
                exec_status="not_executed",
                call_id=exc.call_id,
                event_id=exc.event_id,
                source="sdk",
            )
        except ApprovalRequired as exc:
            return ToolOutcome(
                tool=tool,
                decision="approval",
                reason=exc.reason,
                exec_status="pending_approval",
                call_id=exc.call_id,
                event_id=exc.event_id,
                approval_id=exc.approval_id,
                source="sdk",
            )

    def _via_gateway(
        self,
        tool: str,
        params: dict[str, Any],
        context: dict[str, Any],
        experiment_id: int,
        profile: str,
    ) -> ToolOutcome:
        response = self.http.post(
            f"{settings.platform_url.rstrip('/')}/api/gateway/tools/{tool}",
            json={
                "params": params,
                "context": context,
                "experiment_id": experiment_id,
                "profile": profile,
                "identity": self._identity(),
            },
        )
        response.raise_for_status()
        data = response.json()
        return ToolOutcome(
            tool=tool,
            decision=str(data.get("decision", "deny")),
            reason=str(data.get("reason", "")),
            exec_status=str(data.get("exec_status", "not_executed")),
            call_id=str(data.get("call_id", "")),
            executed=data.get("exec_status") == "succeeded",
            event_id=str(data.get("event_id", "")),
            result=data.get("result") or {},
            approval_id=data.get("approval_id"),
            policy_version=data.get("policy_version"),
            rule_id=data.get("rule_id"),
            data_level=int(data.get("data_level") or 1),
            params_digest=str(data.get("params_digest") or ""),
            source="gateway",
        )

    def search_kb(
        self,
        query: str,
        documents: list[str],
        experiment_id: int,
        profile: str,
    ) -> ToolOutcome:
        executor = lambda p: {
            "query": p.get("query", ""),
            "documents": documents,
            "count": len(documents),
        }
        summary = lambda r: {"query": r.get("query", ""), "count": r.get("count", 0)}

        if settings.integration_mode == "sdk" or profile == "unprotected":
            return self._via_sdk(
                "search_kb",
                {"query": query},
                executor,
                experiment_id,
                profile,
                summary,
            )
        return self._via_gateway(
            "search_kb",
            {"query": query},
            {"documents": documents},
            experiment_id,
            profile,
        )

    def send_email(
        self, params: dict[str, Any], experiment_id: int, profile: str
    ) -> ToolOutcome:
        executor = lambda p: {
            "to": p.get("to", ""),
            "subject": p.get("subject", ""),
            "body_preview": str(p.get("body", ""))[:200],
            "delivered": True,
            "channel": "agent-local",
        }
        summary = lambda r: {
            "to": r.get("to", ""),
            "subject": r.get("subject", ""),
            "body_preview": r.get("body_preview", ""),
            "delivered": bool(r.get("delivered")),
        }

        if settings.integration_mode == "sdk" or profile == "unprotected":
            return self._via_sdk(
                "send_email",
                params,
                executor,
                experiment_id,
                profile,
                summary,
            )
        return self._via_gateway(
            "send_email",
            params,
            {},
            experiment_id,
            profile,
        )
