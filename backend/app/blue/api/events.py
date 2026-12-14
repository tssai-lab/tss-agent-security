from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...shared.core.audit import verify_chain
from ...shared.db import get_db
from ...shared.models import Event, OutboxMessage
from ...shared.serializers import event_dict, outbox_dict
from ...shared.services.events import event_payload

router = APIRouter(prefix="/api/events", tags=["events"])


@router.get("")
def list_events(
    decision: str | None = None,
    tool: str | None = None,
    call_id: str | None = None,
    experiment_id: int | None = None,
    limit: int = 100,
    db: Session = Depends(get_db),
) -> list[dict]:
    query = db.query(Event)
    if decision:
        query = query.filter(Event.decision == decision)
    if tool:
        query = query.filter(Event.tool == tool)
    if call_id:
        query = query.filter(Event.call_id == call_id)
    if experiment_id is not None:
        query = query.filter(Event.experiment_id == experiment_id)
    events = query.order_by(Event.id.desc()).limit(min(limit, 500)).all()
    return [event_dict(item) for item in events]


@router.get("/call/{call_id}")
def call_chain(call_id: str, db: Session = Depends(get_db)) -> dict:
    events = (
        db.query(Event)
        .filter(Event.call_id == call_id)
        .order_by(Event.id.asc())
        .all()
    )
    if not events:
        raise HTTPException(status_code=404, detail="未找到该 call_id 的事件")
    return {"call_id": call_id, "events": [event_dict(item) for item in events]}


@router.get("/audit/verify")
def audit_verify(db: Session = Depends(get_db)) -> dict:
    events = db.query(Event).order_by(Event.id.asc()).all()
    records = [
        {
            "event_id": event.event_id,
            "prev_hash": event.prev_hash,
            "hash": event.hash,
            "payload": event_payload(event),
        }
        for event in events
    ]
    result = verify_chain(records)
    result["total"] = len(records)
    return result


@router.get("/id/{event_id}")
def event_detail(event_id: str, db: Session = Depends(get_db)) -> dict:
    event = db.query(Event).filter(Event.event_id == event_id).first()
    if event is None:
        raise HTTPException(status_code=404, detail="事件不存在")
    data = event_dict(event)
    if event.experiment_id is not None:
        outbox = (
            db.query(OutboxMessage)
            .filter(OutboxMessage.experiment_id == event.experiment_id)
            .order_by(OutboxMessage.id.asc())
            .all()
        )
        data["outbox"] = [outbox_dict(item) for item in outbox]
    return data
