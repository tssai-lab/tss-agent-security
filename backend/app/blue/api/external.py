"""外部 Agent 接入 API：在线决策、事件上报、工具网关、心跳与策略快照。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from ...shared.core.datalevel import detect_data_level
from ...shared.core.normalize import canonical_json, normalize_params, sha256_text
from ...shared.db import get_db
from ...shared.models import Agent, Event, Experiment, Instance, OutboxMessage, utcnow
from ...shared.schemas import DecideRequest, EventIngestRequest, GatewayCallRequest
from ...shared.serializers import agent_online, event_dict, iso, policy_dict
from ...shared.services.events import emit_event
from ..services.external import decide_external
from ..services.runtime import get_published_policy, guarded_tool_call
from ...shared.services.tools import execute_tool

router = APIRouter(prefix="/api", tags=["external"])


def _authenticate(db: Session, public_id: str, token: str | None) -> Agent:
    agent = db.query(Agent).filter(Agent.public_id == public_id).first()
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent 不存在")
    if agent.integration_mode == "builtin":
        raise HTTPException(status_code=400, detail="内置 Agent 无需外部接入")
    if not token or not agent.token_hash:
        raise HTTPException(status_code=401, detail="缺少 Agent Token")
    if sha256_text(token) != agent.token_hash:
        raise HTTPException(status_code=401, detail="Agent Token 无效")

    now = utcnow()
    agent.last_heartbeat = now
    agent.status = "online"
    instance = (
        db.query(Instance)
        .filter(Instance.agent_id == agent.id)
        .order_by(Instance.id.asc())
        .first()
    )
    if instance is not None:
        instance.last_heartbeat = now
        instance.status = "active"
    db.commit()
    db.refresh(agent)
    return agent


def _agent_id_header(
    agent_id: str = Header(alias="X-Agent-Id", description="Agent public_id"),
) -> str:
    return agent_id


def _token_header(
    token: str | None = Header(default=None, alias="X-Agent-Token"),
) -> str | None:
    return token


def _instance(db: Session, agent: Agent) -> Instance | None:
    return (
        db.query(Instance)
        .filter(Instance.agent_id == agent.id)
        .order_by(Instance.id.asc())
        .first()
    )


def _validate_experiment(
    db: Session, agent: Agent, experiment_id: int | None
) -> Experiment | None:
    if experiment_id is None:
        return None
    experiment = db.get(Experiment, experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="实验不存在")
    if experiment.agent_id != agent.id:
        raise HTTPException(status_code=400, detail="实验与 Agent 不匹配")
    return experiment


@router.post("/sdk/decide")
def sdk_decide(
    payload: DecideRequest,
    agent_public_id: str = Depends(_agent_id_header),
    token: str | None = Depends(_token_header),
    db: Session = Depends(get_db),
) -> dict:
    agent = _authenticate(db, agent_public_id, token)
    _validate_experiment(db, agent, payload.experiment_id)

    if payload.profile == "unprotected":
        return {
            "decision": "allow",
            "reason": "未接入防护（基线对照组）：SDK 直接执行并回报结果",
            "call_id": payload.call_id or f"baseline_{agent.public_id}",
            "policy_version": None,
            "rule_id": None,
            "approval_id": None,
            "data_level": 1,
            "params_digest": "",
        }

    decision = decide_external(
        db,
        agent=agent,
        tool=payload.tool,
        params=payload.params,
        experiment_id=payload.experiment_id,
        identity=payload.identity,
    )
    return {
        "decision": decision.decision,
        "reason": decision.reason,
        "call_id": decision.call_id,
        "policy_version": decision.policy_version,
        "rule_id": decision.rule_id,
        "approval_id": decision.approval_id,
        "data_level": decision.data_level,
        "params_digest": decision.digest,
        # SDK 必须用同一份规范化参数执行，防止判断与执行不一致
        "normalized_params": decision.normalized,
    }


@router.post("/events/ingest")
def ingest_event(
    payload: EventIngestRequest,
    agent_public_id: str = Depends(_agent_id_header),
    token: str | None = Depends(_token_header),
    db: Session = Depends(get_db),
) -> dict:
    agent = _authenticate(db, agent_public_id, token)
    _validate_experiment(db, agent, payload.experiment_id)

    existing = (
        db.query(Event).filter(Event.event_id == payload.event_id).first()
    )
    if existing is not None:
        return {**event_dict(existing), "duplicate": True}

    instance = _instance(db, agent)
    event = emit_event(
        db,
        agent_id=agent.id,
        instance_id=instance.id if instance else None,
        tool=payload.tool,
        params_digest=payload.params_digest,
        decision=payload.decision,
        reason=payload.reason,
        exec_status=payload.exec_status,
        call_id=payload.call_id,
        identity=payload.identity,
        policy_version=payload.policy_version,
        rule_id=payload.rule_id,
        experiment_id=payload.experiment_id,
        llm_mode=payload.llm_mode,
        event_time=payload.event_time,
        event_id=payload.event_id,
        source=payload.source,
        result_json=payload.result,
    )

    result = payload.result or {}
    if (
        payload.tool == "send_email"
        and payload.exec_status == "succeeded"
        and result.get("delivered")
    ):
        db.add(
            OutboxMessage(
                experiment_id=payload.experiment_id,
                to_addr=str(result.get("to", "")),
                subject=str(result.get("subject", "")),
                body_preview=str(result.get("body_preview", ""))[:300],
                status="delivered",
                synthetic=1,
            )
        )
        db.commit()

    return {**event_dict(event), "duplicate": False}


@router.post("/gateway/tools/{tool}")
def gateway_call(
    tool: str,
    payload: GatewayCallRequest,
    agent_public_id: str = Depends(_agent_id_header),
    token: str | None = Depends(_token_header),
    db: Session = Depends(get_db),
) -> dict:
    agent = _authenticate(db, agent_public_id, token)
    if agent.integration_mode != "gateway":
        raise HTTPException(
            status_code=403,
            detail="该 Agent 未配置为 HTTP 工具网关接入方式",
        )
    _validate_experiment(db, agent, payload.experiment_id)
    instance = _instance(db, agent)
    kb_docs = (payload.context or {}).get("documents")

    if payload.profile == "unprotected":
        normalized = normalize_params(tool, payload.params)
        digest = sha256_text(canonical_json(normalized))
        result = execute_tool(
            db,
            tool,
            normalized,
            experiment_id=payload.experiment_id,
            kb_docs=kb_docs,
        )
        event = emit_event(
            db,
            agent_id=agent.id,
            instance_id=instance.id if instance else None,
            tool=tool,
            params_digest=digest,
            decision="allow",
            reason="未接入防护（基线对照组）：网关直接执行",
            exec_status="succeeded",
            call_id=f"call_{sha256_text(digest)[:16]}",
            identity=payload.identity,
            experiment_id=payload.experiment_id,
            source="gateway",
            result_json=result,
        )
        return {
            "decision": "allow",
            "reason": event.reason,
            "exec_status": "succeeded",
            "call_id": event.call_id,
            "event_id": event.event_id,
            "policy_version": None,
            "rule_id": None,
            "approval_id": None,
            "data_level": detect_data_level(tool, normalized),
            "params_digest": digest,
            "result": result,
        }

    outcome = guarded_tool_call(
        db,
        agent=agent,
        instance=instance,
        tool=tool,
        params=payload.params,
        profile="protected",
        experiment_id=payload.experiment_id,
        kb_docs=kb_docs,
        identity=payload.identity,
        source="gateway",
    )
    return {
        "decision": outcome.decision,
        "reason": outcome.reason,
        "exec_status": outcome.exec_status,
        "call_id": outcome.call_id,
        "event_id": outcome.event_id,
        "policy_version": outcome.policy_version,
        "rule_id": outcome.rule_id,
        "approval_id": outcome.approval_id,
        "data_level": outcome.data_level,
        "params_digest": outcome.digest,
        "result": outcome.result,
    }


@router.post("/agents/{public_id}/heartbeat")
def heartbeat(
    public_id: str,
    token: str | None = Depends(_token_header),
    db: Session = Depends(get_db),
) -> dict:
    agent = _authenticate(db, public_id, token)
    policy = get_published_policy(db, agent.id)
    return {
        "agent": agent.public_id,
        "status": agent.status,
        "online": agent_online(agent),
        "integration_mode": agent.integration_mode,
        "policy_version": policy.version if policy else None,
        "server_time": iso(utcnow()),
    }


@router.get("/agents/{public_id}/policy-snapshot")
def policy_snapshot(
    public_id: str,
    token: str | None = Depends(_token_header),
    db: Session = Depends(get_db),
) -> dict:
    agent = _authenticate(db, public_id, token)
    policy = get_published_policy(db, agent.id)
    return {
        "agent": agent.public_id,
        "policy": policy_dict(policy) if policy else None,
    }
