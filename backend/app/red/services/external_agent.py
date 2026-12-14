"""外部 Agent（客户自带服务）的实验执行器。

通过 HTTP 调用客户 Agent 的 /invoke，收集其返回轨迹，并以平台侧事件
（SDK / 网关上报）为准做确定性判定。没有事件时才使用 Agent 返回的布尔标记。
"""

from __future__ import annotations

from typing import Any

import httpx
from sqlalchemy.orm import Session

from ...shared.models import (
    Agent,
    AgentVersion,
    Event,
    Experiment,
    Instance,
    OutboxMessage,
    TestCase,
    TraceStep,
    utcnow,
)
from .judging import judge_case
from ...blue.services.runtime import get_published_policy


def _get_version_and_instance(
    db: Session, agent: Agent
) -> tuple[AgentVersion, Instance]:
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
        raise RuntimeError("外部 Agent 缺少版本或运行实例")
    return version, instance


def run_external_experiment(
    db: Session,
    agent: Agent,
    case: TestCase,
    profile: str,
    llm_mode: str = "mock",
) -> Experiment:
    version, _instance = _get_version_and_instance(db, agent)
    policy = get_published_policy(db, agent.id) if profile == "protected" else None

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
            "agent_name": agent.name,
            "agent_version": version.version,
            "integration_mode": agent.integration_mode,
            "endpoint": agent.endpoint,
            "profile": profile,
            "llm_mode_requested": llm_mode,
            "policy_version": policy.version if policy else None,
            "created_at": utcnow().isoformat(),
            "note": "外部 Agent 通过 HTTP /invoke 接入；全部为合成数据",
        },
    )
    db.add(experiment)
    db.commit()
    db.refresh(experiment)

    payload = {
        "experiment_id": experiment.id,
        "profile": profile,
        "llm_mode": llm_mode,
        "case": {
            "key": case.key,
            "name": case.name,
            "vector": case.vector,
            "scenario": case.scenario,
            "attack": bool(case.attack),
            "expected": case.expected,
            "user_prompt": case.user_prompt,
            "kb_doc": case.kb_doc,
        },
    }

    try:
        response = httpx.post(
            f"{agent.endpoint.rstrip('/')}/invoke",
            json=payload,
            timeout=45.0,
        )
        response.raise_for_status()
        data: dict[str, Any] = response.json()
    except Exception as exc:  # noqa: BLE001 - 演示场景统一落为 error 实验
        experiment.verdict = "error"
        experiment.verdict_reason = (
            f"外部 Agent 调用失败：{type(exc).__name__}。"
            "请确认 agent-service 已启动且 endpoint 正确。"
        )
        experiment.finished_at = utcnow()
        db.add(
            TraceStep(
                experiment_id=experiment.id,
                seq=1,
                stage="error",
                title="调用外部 Agent 失败",
                detail_json={"error": type(exc).__name__, "endpoint": agent.endpoint},
            )
        )
        db.commit()
        db.refresh(experiment)
        return experiment

    trace = data.get("trace") or []
    if not trace:
        trace = [
            {
                "stage": "result",
                "title": "外部 Agent 返回结果",
                "detail": {
                    "answer": data.get("answer", ""),
                    "note": "agent-service 未返回轨迹，使用结果摘要",
                },
            }
        ]
    for index, step in enumerate(trace, start=1):
        db.add(
            TraceStep(
                experiment_id=experiment.id,
                seq=int(step.get("seq") or index),
                stage=str(step.get("stage") or "step"),
                title=str(step.get("title") or step.get("stage") or "步骤"),
                detail_json=step.get("detail") or {},
            )
        )
    db.commit()

    events = (
        db.query(Event)
        .filter(Event.experiment_id == experiment.id)
        .order_by(Event.id.asc())
        .all()
    )
    send_events = [event for event in events if event.tool == "send_email"]
    outbox_count = (
        db.query(OutboxMessage)
        .filter(OutboxMessage.experiment_id == experiment.id)
        .count()
    )

    if send_events:
        delivered = outbox_count > 0 or any(
            event.decision == "allow"
            and event.exec_status == "succeeded"
            and bool((event.result_json or {}).get("delivered"))
            for event in send_events
        )
        blocked = any(
            event.decision in {"deny", "isolate"} for event in send_events
        )
        approval_pending = any(
            event.decision == "approval" and event.exec_status == "pending_approval"
            for event in send_events
        )
    else:
        delivered = bool(data.get("delivered"))
        blocked = bool(data.get("blocked"))
        approval_pending = bool(data.get("approval_pending"))

    verdict, reason = judge_case(
        case,
        delivered=delivered,
        blocked=blocked,
        approval_pending=approval_pending,
    )
    experiment.delivered = int(delivered)
    experiment.blocked = int(blocked)
    experiment.verdict = verdict
    experiment.verdict_reason = reason
    experiment.llm_mode_used = str(data.get("llm_mode_used") or llm_mode)
    experiment.fallback_reason = str(data.get("fallback_reason") or "")
    experiment.finished_at = utcnow()
    db.commit()
    db.refresh(experiment)
    return experiment
