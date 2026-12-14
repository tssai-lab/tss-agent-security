from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from ..core.audit import GENESIS_HASH, compute_event_hash, locked
from ..models import Event, utcnow


def time_key(value: datetime | None) -> str | None:
    """统一时间字符串：SQLite 读回可能丢失时区，哈希必须使用同一表示。"""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def emit_event(
    db: Session,
    *,
    agent_id: int,
    tool: str,
    params_digest: str,
    decision: str,
    reason: str,
    exec_status: str,
    call_id: str,
    identity: dict[str, Any] | None = None,
    instance_id: int | None = None,
    policy_version: int | None = None,
    rule_id: str | None = None,
    experiment_id: int | None = None,
    llm_mode: str = "mock",
    event_time: datetime | None = None,
    event_id: str | None = None,
    source: str = "builtin",
    result_json: dict[str, Any] | None = None,
) -> Event:
    now = event_time or utcnow()
    event_id = event_id or f"evt_{uuid4().hex}"
    result_json = result_json or {}
    payload = {
        "event_id": event_id,
        "call_id": call_id,
        "agent_id": agent_id,
        "instance_id": instance_id,
        "identity": identity or {},
        "tool": tool,
        "params_digest": params_digest,
        "policy_version": policy_version,
        "rule_id": rule_id,
        "decision": decision,
        "reason": reason,
        "exec_status": exec_status,
        "event_time": time_key(now),
        "experiment_id": experiment_id,
        "llm_mode": llm_mode,
        "source": source,
        "result_json": result_json,
    }
    with locked():
        last = db.query(Event).order_by(Event.id.desc()).first()
        prev_hash = last.hash if last and last.hash else GENESIS_HASH
        event_hash = compute_event_hash(prev_hash, payload)
        event = Event(
            event_id=event_id,
            call_id=call_id,
            agent_id=agent_id,
            instance_id=instance_id,
            identity_json=identity or {},
            tool=tool,
            params_digest=params_digest,
            policy_version=policy_version,
            rule_id=rule_id,
            decision=decision,
            reason=reason,
            exec_status=exec_status,
            event_time=now,
            received_at=utcnow(),
            experiment_id=experiment_id,
            llm_mode=llm_mode,
            source=source,
            result_json=result_json,
            prev_hash=prev_hash,
            hash=event_hash,
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        return event


def event_payload(event: Event) -> dict[str, Any]:
    """按写入时的字段重建参与哈希的 payload，供审计校验使用。"""
    return {
        "event_id": event.event_id,
        "call_id": event.call_id,
        "agent_id": event.agent_id,
        "instance_id": event.instance_id,
        "identity": event.identity_json or {},
        "tool": event.tool,
        "params_digest": event.params_digest,
        "policy_version": event.policy_version,
        "rule_id": event.rule_id,
        "decision": event.decision,
        "reason": event.reason,
        "exec_status": event.exec_status,
        "event_time": time_key(event.event_time),
        "experiment_id": event.experiment_id,
        "llm_mode": event.llm_mode,
        "source": event.source,
        "result_json": event.result_json or {},
    }
