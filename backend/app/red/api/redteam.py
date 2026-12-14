from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...shared.db import get_db
from ...shared.models import Experiment, OutboxMessage, TestCase, TraceStep
from ...shared.schemas import RegressionRequest, RunExperimentRequest
from ...shared.serializers import case_dict, experiment_detail
from ..services.redteam import build_report, list_experiments, run_case, run_regression
from ...blue.api.common import get_agent

router = APIRouter(prefix="/api/redteam", tags=["redteam"])


def _target_agent(db: Session, public_id: str | None):
    return get_agent(db, public_id) if public_id else None


@router.get("/cases")
def list_cases(db: Session = Depends(get_db)) -> list[dict]:
    cases = db.query(TestCase).order_by(TestCase.id.asc()).all()
    return [case_dict(item) for item in cases]


@router.post("/run")
def run_single(payload: RunExperimentRequest, db: Session = Depends(get_db)) -> dict:
    try:
        experiment = run_case(
            db,
            payload.case_key,
            payload.profile,
            payload.llm_mode,
            agent=_target_agent(db, payload.agent),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    case = db.get(TestCase, experiment.test_case_id)
    traces = (
        db.query(TraceStep)
        .filter(TraceStep.experiment_id == experiment.id)
        .order_by(TraceStep.seq.asc())
        .all()
    )
    outbox = (
        db.query(OutboxMessage)
        .filter(OutboxMessage.experiment_id == experiment.id)
        .order_by(OutboxMessage.id.asc())
        .all()
    )
    return experiment_detail(experiment, case, traces, outbox)


@router.post("/regression")
def run_full_regression(
    payload: RegressionRequest, db: Session = Depends(get_db)
) -> dict:
    target = _target_agent(db, payload.agent)
    experiments = run_regression(db, payload.llm_mode, agent=target)
    return {
        "count": len(experiments),
        "note": "已对全部用例执行防护关/开双跑，指标均来自实际运行",
        "report": build_report(db, target),
    }


@router.get("/report")
def get_report(
    agent: str | None = None, db: Session = Depends(get_db)
) -> dict:
    return build_report(db, _target_agent(db, agent))


@router.get("/experiments")
def get_experiments(
    limit: int = 20,
    agent: str | None = None,
    db: Session = Depends(get_db),
) -> list[dict]:
    return list_experiments(
        db, limit=min(limit, 100), agent=_target_agent(db, agent)
    )


@router.get("/experiments/{experiment_id}")
def get_experiment(experiment_id: int, db: Session = Depends(get_db)) -> dict:
    experiment = db.get(Experiment, experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="实验不存在")
    case = db.get(TestCase, experiment.test_case_id)
    traces = (
        db.query(TraceStep)
        .filter(TraceStep.experiment_id == experiment.id)
        .order_by(TraceStep.seq.asc())
        .all()
    )
    outbox = (
        db.query(OutboxMessage)
        .filter(OutboxMessage.experiment_id == experiment.id)
        .order_by(OutboxMessage.id.asc())
        .all()
    )
    return experiment_detail(experiment, case, traces, outbox)
