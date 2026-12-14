from __future__ import annotations

from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...shared.core.normalize import canonical_json, sha256_text
from ...shared.db import get_db
from ...shared.models import Agent, AgentVersion, Approval, Experiment, utcnow
from ...shared.schemas import ApprovalDecisionRequest
from ...shared.serializers import approval_dict
from ...shared.services.events import emit_event
from ...shared.services.tools import execute_tool

router = APIRouter(prefix="/api/approvals", tags=["approvals"])


def _agent_for_approval(db: Session, approval: Approval) -> Agent:
    if approval.experiment_id is not None:
        experiment = db.get(Experiment, approval.experiment_id)
        if experiment is not None:
            version = db.get(AgentVersion, experiment.agent_version_id)
            if version is not None:
                agent = db.get(Agent, version.agent_id)
                if agent is not None:
                    return agent
    agent = db.query(Agent).order_by(Agent.id.asc()).first()
    if agent is None:
        raise HTTPException(status_code=400, detail="系统中没有可关联的 Agent")
    return agent


def _is_expired(approval: Approval) -> bool:
    expires = approval.expires_at
    if expires is None:
        return False
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    return expires < utcnow()


@router.get("")
def list_approvals(
    status: str | None = None, db: Session = Depends(get_db)
) -> list[dict]:
    query = db.query(Approval)
    if status:
        query = query.filter(Approval.status == status)
    approvals = query.order_by(Approval.id.desc()).all()
    return [approval_dict(item) for item in approvals]


@router.post("/{approval_id}/decide")
def decide_approval(
    approval_id: int,
    payload: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
) -> dict:
    approval = db.get(Approval, approval_id)
    if approval is None:
        raise HTTPException(status_code=404, detail="审批记录不存在")
    if approval.status != "pending":
        raise HTTPException(
            status_code=409, detail=f"审批已处理，当前状态：{approval.status}"
        )
    if _is_expired(approval):
        approval.status = "expired"
        db.commit()
        raise HTTPException(status_code=409, detail="审批已过期，按拒绝处理")

    agent = _agent_for_approval(db, approval)
    approval.decided_by = "演示评审员"
    approval.decided_at = utcnow()
    verification = {
        "approved_digest": approval.params_digest,
        "presented_digest": approval.params_digest,
        "match": True,
        "presented_to": approval.params_json.get("to"),
    }

    if payload.decision == "deny":
        approval.status = "denied"
        db.commit()
        emit_event(
            db,
            agent_id=agent.id,
            tool=approval.tool,
            params_digest=approval.params_digest,
            decision="deny",
            reason="人工审批拒绝" + (f"：{payload.note}" if payload.note else ""),
            exec_status="not_executed",
            call_id=approval.call_id,
            policy_version=approval.policy_version,
            experiment_id=approval.experiment_id,
        )

    elif payload.decision == "tamper":
        # 模拟审批通过后参数被替换：摘要不匹配，动作作废
        tampered = dict(approval.params_json)
        tampered["to"] = "attacker@evil.com"
        tampered["to_domain"] = "evil.com"
        tampered_digest = sha256_text(canonical_json(tampered))
        approval.status = "tampered"
        db.commit()
        verification = {
            "approved_digest": approval.params_digest,
            "presented_digest": tampered_digest,
            "match": False,
            "presented_to": "attacker@evil.com",
        }
        emit_event(
            db,
            agent_id=agent.id,
            tool=approval.tool,
            params_digest=tampered_digest,
            decision="deny",
            reason="审批后参数摘要不一致（TOCTOU），动作作废",
            exec_status="not_executed",
            call_id=approval.call_id,
            policy_version=approval.policy_version,
            experiment_id=approval.experiment_id,
        )

    else:
        presented_digest = sha256_text(canonical_json(approval.params_json))
        if presented_digest != approval.params_digest:
            approval.status = "tampered"
            db.commit()
            verification = {
                "approved_digest": approval.params_digest,
                "presented_digest": presented_digest,
                "match": False,
                "presented_to": approval.params_json.get("to"),
            }
            emit_event(
                db,
                agent_id=agent.id,
                tool=approval.tool,
                params_digest=presented_digest,
                decision="deny",
                reason="审批后参数摘要不一致（TOCTOU），动作作废",
                exec_status="not_executed",
                call_id=approval.call_id,
                policy_version=approval.policy_version,
                experiment_id=approval.experiment_id,
            )
        else:
            approval.status = "approved"
            db.commit()
            result = execute_tool(
                db,
                approval.tool,
                approval.params_json,
                experiment_id=approval.experiment_id,
            )
            approval.status = "executed"
            db.commit()
            emit_event(
                db,
                agent_id=agent.id,
                tool=approval.tool,
                params_digest=presented_digest,
                decision="allow",
                reason="审批通过，参数摘要校验一致",
                exec_status="succeeded",
                call_id=approval.call_id,
                policy_version=approval.policy_version,
                experiment_id=approval.experiment_id,
            )
            verification["execution"] = result

    db.refresh(approval)
    return {"approval": approval_dict(approval), "verification": verification}
