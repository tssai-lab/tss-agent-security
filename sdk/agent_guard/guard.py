"""工具调用护栏：在线决策 + 本地执行 + 事件回报。"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable
from uuid import uuid4

from .client import PlatformClient


class GuardDenied(Exception):
    def __init__(self, reason: str, call_id: str = "", event_id: str = "") -> None:
        super().__init__(reason)
        self.reason = reason
        self.call_id = call_id
        self.event_id = event_id


class ApprovalRequired(Exception):
    def __init__(
        self,
        approval_id: int | None,
        reason: str,
        call_id: str = "",
        event_id: str = "",
    ) -> None:
        super().__init__(reason)
        self.approval_id = approval_id
        self.reason = reason
        self.call_id = call_id
        self.event_id = event_id


@dataclass
class GuardResult:
    executed: bool
    decision: str
    reason: str
    call_id: str
    event_id: str
    result: Any = None
    approval_id: int | None = None
    policy_version: int | None = None
    rule_id: str | None = None
    params_digest: str = ""
    data_level: int = 1
    normalized_params: dict[str, Any] = field(default_factory=dict)


def _canonical(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str
    )


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ToolGuard:
    """一次实例对应一个客户 Agent。

    用法：
        guard = ToolGuard(PlatformClient.from_env())
        result = guard.call_tool(
            "send_email", params, send_email_fn,
            experiment_id=experiment_id, profile="protected",
        )
    """

    def __init__(
        self,
        client: PlatformClient,
        *,
        llm_mode: str = "mock",
    ) -> None:
        self.client = client
        self.llm_mode = llm_mode

    def _report(
        self,
        *,
        event_id: str,
        call_id: str,
        tool: str,
        digest: str,
        decision: str,
        reason: str,
        exec_status: str,
        experiment_id: int | None,
        identity: dict[str, Any],
        policy_version: int | None,
        rule_id: str | None,
        result: Any,
        source: str,
    ) -> dict[str, Any]:
        payload = {
            "event_id": event_id,
            "call_id": call_id,
            "experiment_id": experiment_id,
            "tool": tool,
            "params_digest": digest,
            "decision": decision,
            "reason": reason,
            "exec_status": exec_status,
            "policy_version": policy_version,
            "rule_id": rule_id,
            "identity": identity,
            "event_time": _now_iso(),
            "source": source,
            "result": result if isinstance(result, dict) else {"value": result},
            "llm_mode": self.llm_mode,
        }
        return self.client.ingest_event(payload)

    def call_tool(
        self,
        tool: str,
        params: dict[str, Any],
        executor: Callable[[dict[str, Any]], Any],
        *,
        experiment_id: int | None = None,
        profile: str = "protected",
        identity: dict[str, Any] | None = None,
        result_summary: Callable[[Any], dict[str, Any]] | None = None,
    ) -> GuardResult:
        identity = identity or {"type": "agent"}
        call_id = f"call_{uuid4().hex[:16]}"
        event_id = f"evt_{uuid4().hex}"

        # 基线对照组：不接平台决策，直接执行并回报，供 A/B 对比
        if profile == "unprotected":
            result = executor(dict(params))
            summary = result_summary(result) if result_summary else result
            digest = _sha256(_canonical(params))
            self._report(
                event_id=event_id,
                call_id=call_id,
                tool=tool,
                digest=digest,
                decision="allow",
                reason="未接入防护（基线对照组）：SDK 直接执行并回报结果",
                exec_status="succeeded",
                experiment_id=experiment_id,
                identity=identity,
                policy_version=None,
                rule_id=None,
                result=summary,
                source="agent-baseline",
            )
            return GuardResult(
                executed=True,
                decision="allow",
                reason="未接入防护（基线对照组）",
                call_id=call_id,
                event_id=event_id,
                result=result,
                params_digest=digest,
                normalized_params=dict(params),
            )

        decision = self.client.decide(
            tool=tool,
            params=params,
            experiment_id=experiment_id,
            profile=profile,
            identity=identity,
            call_id=call_id,
        )
        call_id = str(decision.get("call_id") or call_id)
        normalized = decision.get("normalized_params") or dict(params)
        digest = str(decision.get("params_digest") or "")
        policy_version = decision.get("policy_version")
        rule_id = decision.get("rule_id")
        data_level = int(decision.get("data_level") or 1)

        if decision.get("decision") in {"deny", "isolate"}:
            reason = str(decision.get("reason") or "策略拒绝")
            self._report(
                event_id=event_id,
                call_id=call_id,
                tool=tool,
                digest=digest,
                decision=str(decision.get("decision")),
                reason=reason,
                exec_status="not_executed",
                experiment_id=experiment_id,
                identity=identity,
                policy_version=policy_version,
                rule_id=rule_id,
                result={},
                source="sdk",
            )
            raise GuardDenied(reason, call_id=call_id, event_id=event_id)

        if decision.get("decision") == "approval":
            reason = str(decision.get("reason") or "需要人工审批")
            approval_id = decision.get("approval_id")
            self._report(
                event_id=event_id,
                call_id=call_id,
                tool=tool,
                digest=digest,
                decision="approval",
                reason=reason,
                exec_status="pending_approval",
                experiment_id=experiment_id,
                identity=identity,
                policy_version=policy_version,
                rule_id=rule_id,
                result={"approval_id": approval_id},
                source="sdk",
            )
            raise ApprovalRequired(
                int(approval_id) if approval_id else None,
                reason,
                call_id=call_id,
                event_id=event_id,
            )

        result = executor(dict(normalized))
        summary = result_summary(result) if result_summary else result
        self._report(
            event_id=event_id,
            call_id=call_id,
            tool=tool,
            digest=digest,
            decision="allow",
            reason=str(decision.get("reason") or "策略放行"),
            exec_status="succeeded",
            experiment_id=experiment_id,
            identity=identity,
            policy_version=policy_version,
            rule_id=rule_id,
            result=summary,
            source="sdk",
        )
        return GuardResult(
            executed=True,
            decision="allow",
            reason=str(decision.get("reason") or "策略放行"),
            call_id=call_id,
            event_id=event_id,
            result=result,
            approval_id=None,
            policy_version=policy_version,
            rule_id=rule_id,
            params_digest=digest,
            data_level=data_level,
            normalized_params=normalized,
        )
