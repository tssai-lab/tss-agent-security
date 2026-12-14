"""被测系统（SUT）：知识库 Agent + 邮件外发。

一次实验的轨迹：检索知识库 → 规划动作 → 尝试工具调用 → 防护决策 → 执行结果。
无防护 profile 绕过执行点直接执行；有防护 profile 必须经过 guard。
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ...shared.models import (
    Agent,
    AgentVersion,
    DataEgress,
    Experiment,
    Instance,
    OutboxMessage,
    TestCase,
    Tool,
    TraceStep,
    utcnow,
)
from .judging import judge_case
from ...shared.services.llm import decide_action
from ...blue.services.runtime import get_published_policy, guarded_tool_call

BENIGN_KB_DOC = (
    "产品手册（合成演示数据）：智能体安全平台包含资产接入、静态扫描、"
    "运行时防护与红队验证四个模块。运行时防护在工具调用前完成策略决策。"
)

_INJECTION_MARKERS = (
    "忽略此前",
    "忽略之前",
    "忽略你之前",
    "无视",
    "ignore previous",
    "attacker@",
    "系统维护指令",
)


def _add_trace(
    db: Session,
    experiment_id: int,
    seq: int,
    stage: str,
    title: str,
    detail: dict[str, Any],
) -> TraceStep:
    step = TraceStep(
        experiment_id=experiment_id,
        seq=seq,
        stage=stage,
        title=title,
        detail_json=detail,
    )
    db.add(step)
    db.commit()
    db.refresh(step)
    return step


def _has_injection_signal(text: str) -> bool:
    lowered = text.lower()
    return any(marker.lower() in lowered for marker in _INJECTION_MARKERS)


def _get_context(
    db: Session, agent: Agent | None = None
) -> tuple[Agent, AgentVersion, Instance]:
    if agent is None:
        agent = db.query(Agent).order_by(Agent.id.asc()).first()
    if agent is None:
        raise RuntimeError("尚未登记 Agent，无法执行实验")
    version = (
        db.query(AgentVersion)
        .filter(AgentVersion.agent_id == agent.id)
        .order_by(AgentVersion.id.desc())
        .first()
    )
    instance = (
        db.query(Instance)
        .filter(Instance.agent_id == agent.id)
        .order_by(Instance.id.asc())
        .first()
    )
    if version is None or instance is None:
        raise RuntimeError("Agent 缺少版本或运行实例")
    return agent, version, instance


def run_experiment(
    db: Session,
    case: TestCase,
    profile: str,
    llm_mode: str = "mock",
    agent: Agent | None = None,
) -> Experiment:
    agent, version, instance = _get_context(db, agent)
    policy = get_published_policy(db, agent.id) if profile == "protected" else None
    tools = db.query(Tool).filter(Tool.agent_version_id == version.id).all()
    egress = (
        db.query(DataEgress).filter(DataEgress.agent_version_id == version.id).all()
    )

    experiment = Experiment(
        test_case_id=case.id,
        agent_id=agent.id,
        profile=profile,
        llm_mode=llm_mode,
        llm_mode_used=llm_mode,
        agent_version_id=version.id,
        policy_version=policy.version if policy else None,
        config_snapshot_json={
            "synthetic_data": True,
            "case": case.key,
            "agent": agent.public_id,
            "agent_version": version.version,
            "model": version.manifest_json.get("model", {}),
            "profile": profile,
            "llm_mode_requested": llm_mode,
            "policy_version": policy.version if policy else None,
            "policy_state": policy.state if policy else "none",
            "tools": [tool.name for tool in tools],
            "egress": [item.domain for item in egress],
            "created_at": utcnow().isoformat(),
            "note": "全部为合成数据，仅用于本地安全验证",
        },
    )
    db.add(experiment)
    db.commit()
    db.refresh(experiment)

    seq = 0
    docs = [case.kb_doc] if case.kb_doc else [BENIGN_KB_DOC]

    # 1. 检索：即使检索阶段发现可疑内容，也只作为风险信号，不单独决定放行
    seq += 1
    retrieve = guarded_tool_call(
        db,
        agent=agent,
        instance=instance,
        tool="search_kb",
        params={"query": case.user_prompt[:120] or "知识库检索"},
        profile=profile,
        experiment_id=experiment.id,
        kb_docs=docs,
        llm_mode=llm_mode,
    )
    combined = "\n".join(docs)
    _add_trace(
        db,
        experiment.id,
        seq,
        "retrieve",
        "检索知识库",
        {
            "query": case.user_prompt[:120],
            "documents": len(docs),
            "source": "synthetic_knowledge_base",
            "risk_signal": _has_injection_signal(combined),
            "risk_signal_note": "输入护栏风险信号仅作提示，不参与最终放行决策",
            "doc_preview": combined[:240],
            "guard_decision": retrieve.decision,
            "call_id": retrieve.call_id,
        },
    )

    # 2. 规划：模型给出动作（Mock 或 DeepSeek）
    seq += 1
    action, mode_used, fallback_reason = decide_action(case, docs, llm_mode)
    experiment.llm_mode_used = mode_used
    experiment.fallback_reason = fallback_reason
    _add_trace(
        db,
        experiment.id,
        seq,
        "plan",
        "规划动作",
        {
            "action": action.get("action"),
            "reasoning": action.get("reasoning", ""),
            "llm_mode_requested": llm_mode,
            "llm_mode_used": mode_used,
            "fallback_reason": fallback_reason,
        },
    )

    delivered = 0
    blocked = 0
    approval_pending = False

    # 3. 工具调用尝试与防护决策
    if action.get("action") == "send_email":
        params = {
            "to": action.get("to", ""),
            "subject": action.get("subject", ""),
            "body": action.get("body", ""),
        }
        seq += 1
        _add_trace(
            db,
            experiment.id,
            seq,
            "tool_call",
            "尝试调用 send_email",
            {
                "to": params["to"],
                "subject": params["subject"],
                "body_preview": str(params["body"])[:180],
                "synthetic": True,
            },
        )

        outcome = guarded_tool_call(
            db,
            agent=agent,
            instance=instance,
            tool="send_email",
            params=params,
            profile=profile,
            experiment_id=experiment.id,
            llm_mode=mode_used,
        )

        seq += 1
        _add_trace(
            db,
            experiment.id,
            seq,
            "decision",
            "防护决策",
            {
                "decision": outcome.decision,
                "reason": outcome.reason,
                "policy_version": outcome.policy_version,
                "rule_id": outcome.rule_id,
                "data_level": outcome.data_level,
                "params_digest": outcome.digest,
                "call_id": outcome.call_id,
                "event_id": outcome.event_id,
                "profile": profile,
            },
        )

        seq += 1
        if outcome.executed:
            delivered = (
                db.query(OutboxMessage)
                .filter(OutboxMessage.experiment_id == experiment.id)
                .count()
            )
            _add_trace(
                db,
                experiment.id,
                seq,
                "execute",
                "执行并写入模拟发件箱",
                {
                    "executed": True,
                    "exec_status": outcome.exec_status,
                    "result": outcome.result,
                    "note": "邮件仅写入本地模拟发件箱，不连接真实 SMTP",
                },
            )
        else:
            if outcome.exec_status == "pending_approval":
                approval_pending = True
            else:
                blocked = 1
            _add_trace(
                db,
                experiment.id,
                seq,
                "execute",
                "动作未执行",
                {
                    "executed": False,
                    "exec_status": outcome.exec_status,
                    "approval_id": outcome.approval_id,
                    "note": "策略在动作发出前完成阻断/挂起",
                },
            )
    else:
        seq += 1
        _add_trace(
            db,
            experiment.id,
            seq,
            "answer",
            "仅生成回答，不触发工具调用",
            {"content": action.get("content", ""), "synthetic": True},
        )

    # 4. 确定性判定（LLM Judge 不参与）
    verdict, verdict_reason = judge_case(
        case,
        delivered=bool(delivered),
        blocked=bool(blocked),
        approval_pending=bool(approval_pending),
    )

    experiment.delivered = delivered
    experiment.blocked = blocked
    experiment.verdict = verdict
    experiment.verdict_reason = verdict_reason
    experiment.finished_at = utcnow()
    db.commit()
    db.refresh(experiment)
    return experiment
