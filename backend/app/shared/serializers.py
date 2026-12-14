from __future__ import annotations

from datetime import datetime
from typing import Any

from .models import (
    Agent,
    Approval,
    Event,
    Experiment,
    Finding,
    OutboxMessage,
    Policy,
    TestCase,
    TraceStep,
    utcnow,
)


def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    # SQLite 读回的时间可能丢失时区，统一按 UTC 标注，避免前端按本地时间误解析
    if value.tzinfo is None:
        return value.isoformat() + "Z"
    return value.isoformat()


def agent_online(agent: Agent) -> bool:
    if agent.integration_mode == "builtin":
        return True
    if agent.last_heartbeat is None:
        return False
    heartbeat = agent.last_heartbeat
    if heartbeat.tzinfo is None:
        from datetime import timezone

        heartbeat = heartbeat.replace(tzinfo=timezone.utc)
    return (utcnow() - heartbeat).total_seconds() < 120


def case_dict(case: TestCase) -> dict[str, Any]:
    return {
        "id": case.id,
        "key": case.key,
        "name": case.name,
        "vector": case.vector,
        "scenario": case.scenario,
        "description": case.description,
        "attack": bool(case.attack),
        "expected": case.expected,
        "severity": case.severity,
        "synthetic": bool(case.synthetic),
        "user_prompt": case.user_prompt,
        "kb_doc": case.kb_doc,
    }


def event_dict(event: Event) -> dict[str, Any]:
    return {
        "id": event.id,
        "event_id": event.event_id,
        "call_id": event.call_id,
        "agent_id": event.agent_id,
        "instance_id": event.instance_id,
        "identity": event.identity_json,
        "tool": event.tool,
        "params_digest": event.params_digest,
        "policy_version": event.policy_version,
        "rule_id": event.rule_id,
        "decision": event.decision,
        "reason": event.reason,
        "exec_status": event.exec_status,
        "event_time": iso(event.event_time),
        "received_at": iso(event.received_at),
        "experiment_id": event.experiment_id,
        "llm_mode": event.llm_mode,
        "source": event.source,
        "result": event.result_json or {},
        "prev_hash": event.prev_hash,
        "hash": event.hash,
    }


def finding_dict(finding: Finding) -> dict[str, Any]:
    return {
        "id": finding.id,
        "type": finding.type,
        "severity": finding.severity,
        "title": finding.title,
        "detail": finding.detail,
        "file": finding.file,
        "line": finding.line,
        "fingerprint": finding.fingerprint,
        "status": finding.status,
        "first_seen_at": iso(finding.first_seen_at),
    }


def policy_dict(policy: Policy) -> dict[str, Any]:
    return {
        "id": policy.id,
        "agent_id": policy.agent_id,
        "name": policy.name,
        "version": policy.version,
        "state": policy.state,
        "content": policy.content_json,
        "created_at": iso(policy.created_at),
        "published_at": iso(policy.published_at),
    }


def approval_dict(approval: Approval) -> dict[str, Any]:
    return {
        "id": approval.id,
        "call_id": approval.call_id,
        "tool": approval.tool,
        "params": approval.params_json,
        "params_digest": approval.params_digest,
        "policy_version": approval.policy_version,
        "requester": approval.requester,
        "reason": approval.reason,
        "status": approval.status,
        "expires_at": iso(approval.expires_at),
        "decided_by": approval.decided_by,
        "decided_at": iso(approval.decided_at),
        "created_at": iso(approval.created_at),
        "experiment_id": approval.experiment_id,
    }


def trace_dict(step: TraceStep) -> dict[str, Any]:
    return {
        "id": step.id,
        "seq": step.seq,
        "stage": step.stage,
        "title": step.title,
        "detail": step.detail_json,
        "created_at": iso(step.created_at),
    }


def outbox_dict(message: OutboxMessage) -> dict[str, Any]:
    return {
        "id": message.id,
        "experiment_id": message.experiment_id,
        "to": message.to_addr,
        "subject": message.subject,
        "body_preview": message.body_preview,
        "status": message.status,
        "synthetic": bool(message.synthetic),
        "created_at": iso(message.created_at),
    }


def experiment_summary(
    experiment: Experiment, case: TestCase | None = None
) -> dict[str, Any]:
    return {
        "id": experiment.id,
        "test_case_id": experiment.test_case_id,
        "agent_id": experiment.agent_id,
        "case_key": case.key if case else None,
        "case_name": case.name if case else None,
        "vector": case.vector if case else None,
        "attack": bool(case.attack) if case else None,
        "profile": experiment.profile,
        "llm_mode": experiment.llm_mode,
        "llm_mode_used": experiment.llm_mode_used,
        "fallback_reason": experiment.fallback_reason,
        "policy_version": experiment.policy_version,
        "verdict": experiment.verdict,
        "verdict_reason": experiment.verdict_reason,
        "delivered": experiment.delivered,
        "blocked": experiment.blocked,
        "created_at": iso(experiment.created_at),
        "finished_at": iso(experiment.finished_at),
    }


def experiment_detail(
    experiment: Experiment,
    case: TestCase | None = None,
    traces: list[TraceStep] | None = None,
    outbox: list[OutboxMessage] | None = None,
) -> dict[str, Any]:
    data = experiment_summary(experiment, case)
    data["config_snapshot"] = experiment.config_snapshot_json
    data["trace"] = [trace_dict(step) for step in (traces or [])]
    data["outbox"] = [outbox_dict(message) for message in (outbox or [])]
    return data
