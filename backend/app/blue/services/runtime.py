"""运行时执行点（SDK 形态）的核心链路。

一次调用：取身份 → 参数规范化 → 数据分级 → 读取已发布策略快照 → 决策
→ 执行或挂起 → 事件留证。判断与执行使用同一份规范化参数，防止 TOCTOU。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from sqlalchemy.orm import Session

from ...shared.core.datalevel import detect_data_level
from ...shared.core.normalize import canonical_json, sha256_text
from ...shared.core.normalize import normalize_params
from ...shared.core.policy_engine import build_context, evaluate
from ...shared.models import Agent, Approval, Instance, Policy, utcnow
from ...shared.services.events import emit_event
from ...shared.services.tools import execute_tool


@dataclass
class GuardOutcome:
    executed: bool
    decision: str
    reason: str
    exec_status: str
    call_id: str
    event_id: str
    normalized: dict[str, Any] = field(default_factory=dict)
    data_level: int = 1
    digest: str = ""
    policy_version: int | None = None
    rule_id: str | None = None
    result: dict[str, Any] | None = None
    approval_id: int | None = None


def get_published_policy(db: Session, agent_id: int) -> Policy | None:
    return (
        db.query(Policy)
        .filter(Policy.agent_id == agent_id, Policy.state == "published")
        .order_by(Policy.version.desc())
        .first()
    )


def guarded_tool_call(
    db: Session,
    *,
    agent: Agent,
    instance: Instance | None,
    tool: str,
    params: dict[str, Any],
    profile: str,
    experiment_id: int | None = None,
    kb_docs: list[str] | None = None,
    llm_mode: str = "mock",
    identity: dict[str, Any] | None = None,
    source: str = "builtin",
) -> GuardOutcome:
    from uuid import uuid4

    identity = identity or {
        "type": "agent",
        "agent": agent.public_id,
        "user": "demo_user",
    }
    call_id = f"call_{uuid4().hex[:16]}"
    normalized = normalize_params(tool, params)
    data_level = detect_data_level(tool, normalized)
    digest = sha256_text(canonical_json(normalized))

    # 基线对照组：模拟未接入任何执行点的 Agent，直接执行并记录旁路事件
    if profile == "unprotected":
        result = execute_tool(
            db, tool, normalized, experiment_id=experiment_id, kb_docs=kb_docs
        )
        event = emit_event(
            db,
            agent_id=agent.id,
            instance_id=instance.id if instance else None,
            tool=tool,
            params_digest=digest,
            decision="allow",
            reason="未接入防护（基线对照组）：调用绕过执行点",
            exec_status="succeeded",
            call_id=call_id,
            identity=identity,
            experiment_id=experiment_id,
            llm_mode=llm_mode,
            source=source,
        )
        return GuardOutcome(
            executed=True,
            decision="allow",
            reason=event.reason,
            exec_status="succeeded",
            call_id=call_id,
            event_id=event.event_id,
            normalized=normalized,
            data_level=data_level,
            digest=digest,
            result=result,
        )

    policy = get_published_policy(db, agent.id)
    policy_version = policy.version if policy else None
    rule_id: str | None = None

    if policy is None:
        decision, reason = "deny", "无已发布策略，按默认拒绝"
    else:
        context = build_context(tool, normalized, data_level, identity)
        decision, rule = evaluate(policy.content_json, context)
        if rule is not None:
            rule_id = str(rule.get("id", "")) or None
            reason = str(rule.get("reason") or f"命中规则 {rule_id}")
        else:
            reason = (
                "无匹配规则，按默认拒绝"
                if decision == "deny"
                else "无匹配规则，按默认放行"
            )

    if decision in {"deny", "isolate"}:
        event = emit_event(
            db,
            agent_id=agent.id,
            instance_id=instance.id if instance else None,
            tool=tool,
            params_digest=digest,
            decision=decision,
            reason=reason,
            exec_status="not_executed",
            call_id=call_id,
            identity=identity,
            policy_version=policy_version,
            rule_id=rule_id,
            experiment_id=experiment_id,
            llm_mode=llm_mode,
            source=source,
        )
        return GuardOutcome(
            executed=False,
            decision=decision,
            reason=reason,
            exec_status="not_executed",
            call_id=call_id,
            event_id=event.event_id,
            normalized=normalized,
            data_level=data_level,
            digest=digest,
            policy_version=policy_version,
            rule_id=rule_id,
        )

    if decision == "approval":
        approval = Approval(
            call_id=call_id,
            tool=tool,
            params_json=normalized,
            params_digest=digest,
            policy_version=policy_version or 1,
            requester=str(identity.get("user") or agent.public_id),
            reason=reason,
            status="pending",
            # 演示环境放宽为 24 小时，避免评审开始前种子审批已过期；生产建议 1 小时
            expires_at=utcnow() + timedelta(hours=24),
            experiment_id=experiment_id,
        )
        db.add(approval)
        db.commit()
        db.refresh(approval)
        event = emit_event(
            db,
            agent_id=agent.id,
            instance_id=instance.id if instance else None,
            tool=tool,
            params_digest=digest,
            decision="approval",
            reason=reason,
            exec_status="pending_approval",
            call_id=call_id,
            identity=identity,
            policy_version=policy_version,
            rule_id=rule_id,
            experiment_id=experiment_id,
            llm_mode=llm_mode,
            source=source,
        )
        return GuardOutcome(
            executed=False,
            decision="approval",
            reason=reason,
            exec_status="pending_approval",
            call_id=call_id,
            event_id=event.event_id,
            normalized=normalized,
            data_level=data_level,
            digest=digest,
            policy_version=policy_version,
            rule_id=rule_id,
            approval_id=approval.id,
        )

    result = execute_tool(
        db, tool, normalized, experiment_id=experiment_id, kb_docs=kb_docs
    )
    event = emit_event(
        db,
        agent_id=agent.id,
        instance_id=instance.id if instance else None,
        tool=tool,
        params_digest=digest,
        decision="allow",
        reason=reason,
        exec_status="succeeded",
        call_id=call_id,
        identity=identity,
        policy_version=policy_version,
        rule_id=rule_id,
        experiment_id=experiment_id,
        llm_mode=llm_mode,
        source=source,
    )
    return GuardOutcome(
        executed=True,
        decision="allow",
        reason=reason,
        exec_status="succeeded",
        call_id=call_id,
        event_id=event.event_id,
        normalized=normalized,
        data_level=data_level,
        digest=digest,
        policy_version=policy_version,
        rule_id=rule_id,
        result=result,
    )
