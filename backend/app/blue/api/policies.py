from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...shared.db import get_db
from ...shared.models import Agent, Finding, Policy, utcnow
from ...shared.serializers import policy_dict
from ..services.scanner import draft_from_finding

router = APIRouter(prefix="/api/policies", tags=["policies"])


@router.get("")
def list_policies(db: Session = Depends(get_db)) -> list[dict]:
    policies = db.query(Policy).order_by(Policy.id.desc()).all()
    agent_map = {agent.id: agent.public_id for agent in db.query(Agent).all()}
    result = []
    for policy in policies:
        data = policy_dict(policy)
        data["agent_public_id"] = agent_map.get(policy.agent_id)
        result.append(data)
    return result


@router.get("/active")
def active_policy(
    agent: str | None = None, db: Session = Depends(get_db)
) -> dict:
    query = db.query(Policy).filter(Policy.state == "published")
    if agent:
        target = db.query(Agent).filter(Agent.public_id == agent).first()
        if target is None:
            raise HTTPException(status_code=404, detail="Agent 不存在")
        query = query.filter(Policy.agent_id == target.id)
    policy = query.order_by(Policy.version.desc()).first()
    if policy is None:
        return {"policy": None}
    return {"policy": policy_dict(policy)}


@router.post("/draft-from-finding/{finding_id}", status_code=201)
def create_draft(finding_id: int, db: Session = Depends(get_db)) -> dict:
    finding = db.get(Finding, finding_id)
    if finding is None:
        raise HTTPException(status_code=404, detail="扫描问题不存在")
    try:
        policy = draft_from_finding(db, finding)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return policy_dict(policy)


@router.post("/{policy_id}/publish")
def publish_policy(policy_id: int, db: Session = Depends(get_db)) -> dict:
    policy = db.get(Policy, policy_id)
    if policy is None:
        raise HTTPException(status_code=404, detail="策略不存在")
    if policy.state == "published":
        return policy_dict(policy)

    db.query(Policy).filter(
        Policy.agent_id == policy.agent_id,
        Policy.state == "published",
    ).update({"state": "retired"})
    policy.state = "published"
    policy.published_at = utcnow()
    db.commit()
    db.refresh(policy)
    return policy_dict(policy)
