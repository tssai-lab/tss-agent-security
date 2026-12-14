"""外部 Agent 的在线决策入口。

与内置 guard 共用同一套参数规范化、数据分级和策略引擎，但不执行工具、
不写事件：SDK 拿到决策后自行执行，并通过 /api/events/ingest 回报结果。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from ...shared.core.datalevel import detect_data_level
from ...shared.core.normalize import canonical_json, normalize_params, sha256_text
from ...shared.core.policy_engine import build_context, evaluate
from ...shared.models import Agent, Approval, utcnow
from .runtime import get_published_policy


@dataclass
class ExternalDecision:
    decision: str
    reason: str
    call_id: str
    normalized: dict[str, Any] = field(default_factory=dict)
    data_level: int = 1
    digest: str = ""
    policy_version: int | None = None
    rule_id: str | None = None
    approval_id: int | None = None


def decide_external(
    db: Session,
    *,
    agent: Agent,
    tool: str,
    params: dict[str, Any],
    experiment_id: int | None,
    identity: dict[str, Any] | None = None,
) -> ExternalDecision:
    identity = identity or {"type": "agent", "agent": agent.public_id}
    call_id = f"call_{uuid4().hex[:16]}"
    normalized = normalize_params(tool, params)
    data_level = detect_data_level(tool, normalized)
    digest = sha256_text(canonical_json(normalized))

    policy = get_published_policy(db, agent.id)
    if policy is None:
        return ExternalDecision(
            decision="deny",
            reason="无已发布策略，按默认拒绝",
            call_id=call_id,
            normalized=normalized,
            data_level=data_level,
            digest=digest,
        )

    context = build_context(tool, normalized, data_level, identity)
    decision, rule = evaluate(policy.content_json, context)
    rule_id = str(rule.get("id", "")) or None if rule else None
    if rule is not None:
        reason = str(rule.get("reason") or f"命中规则 {rule_id}")
    else:
        reason = (
            "无匹配规则，按默认拒绝" if decision == "deny" else "无匹配规则，按默认放行"
        )

    approval_id: int | None = None
    if decision == "approval":
        approval = Approval(
            call_id=call_id,
            tool=tool,
            params_json=normalized,
            params_digest=digest,
            policy_version=policy.version,
            requester=str(identity.get("user") or agent.public_id),
            reason=reason,
            status="pending",
            expires_at=utcnow() + timedelta(hours=24),
            experiment_id=experiment_id,
        )
        db.add(approval)
        db.commit()
        db.refresh(approval)
        approval_id = approval.id

    return ExternalDecision(
        decision=decision,
        reason=reason,
        call_id=call_id,
        normalized=normalized,
        data_level=data_level,
        digest=digest,
        policy_version=policy.version,
        rule_id=rule_id,
        approval_id=approval_id,
    )
