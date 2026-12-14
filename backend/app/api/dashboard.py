from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..shared.db import get_db
from ..shared.models import (
    Agent,
    Approval,
    Event,
    Experiment,
    Finding,
    OutboxMessage,
    Policy,
    Tool,
)
from ..red.services.redteam import build_report, list_experiments
from ..blue.api.common import get_agent

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary")
def summary(
    agent: str | None = None, db: Session = Depends(get_db)
) -> dict:
    target = get_agent(db, agent) if agent else None
    report = build_report(db, target)
    agent_id = report["agent"]["id"]
    decision_rows = (
        db.query(Event.decision, func.count(Event.id))
        .filter(Event.agent_id == agent_id)
        .group_by(Event.decision)
        .all()
    )
    active_policy = (
        db.query(Policy)
        .filter(
            Policy.agent_id == agent_id,
            Policy.state == "published",
        )
        .order_by(Policy.version.desc())
        .first()
    )
    return {
        "agent": report["agent"],
        "counts": {
            "agents": db.query(Agent).count(),
            "tools": db.query(Tool).count(),
            "findings_open": db.query(Finding)
            .filter(Finding.status.in_(["open", "still_present"]))
            .count(),
            "events": db.query(Event).filter(Event.agent_id == agent_id).count(),
            "experiments": db.query(Experiment)
            .filter(Experiment.agent_id == agent_id)
            .count(),
            "approvals_pending": db.query(Approval)
            .filter(Approval.status == "pending")
            .count(),
            "outbox_delivered": db.query(OutboxMessage).count(),
        },
        "decisions": {decision: count for decision, count in decision_rows},
        "active_policy_version": active_policy.version if active_policy else None,
        "metrics": report["metrics"],
        "n": report["n"],
        "disclaimer": report["disclaimer"],
        "recent_experiments": list_experiments(db, limit=6, agent=target),
    }
