from __future__ import annotations

import copy
import re
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...shared.core.default_policy import DEFAULT_POLICY_CONTENT
from ...shared.core.normalize import sha256_text
from ...shared.db import get_db
from ...shared.models import (
    Agent,
    AgentVersion,
    Coverage,
    DataEgress,
    Finding,
    Instance,
    Policy,
    Tool,
    utcnow,
)
from ...shared.schemas import AgentRegisterRequest
from ...shared.serializers import finding_dict
from ..services.scanner import scan_version
from .common import agent_detail, agent_summary, get_agent, latest_version

router = APIRouter(prefix="/api/agents", tags=["agents"])


@router.get("")
def list_agents(db: Session = Depends(get_db)) -> list[dict]:
    agents = db.query(Agent).order_by(Agent.id.asc()).all()
    return [agent_summary(db, agent) for agent in agents]


@router.post("", status_code=201)
def register_agent(
    payload: AgentRegisterRequest, db: Session = Depends(get_db)
) -> dict:
    if payload.integration_mode != "builtin" and not payload.endpoint.strip():
        raise HTTPException(
            status_code=422,
            detail="SDK / 网关接入必须提供 Agent endpoint",
        )

    raw_slug = re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-")
    slug = (raw_slug or "agent")[:16]
    public_id = f"agt_{slug}_{uuid4().hex[:4]}"
    while db.query(Agent).filter(Agent.public_id == public_id).first() is not None:
        public_id = f"agt_{slug}_{uuid4().hex[:4]}"

    raw_token: str | None = None
    token_hash = ""
    if payload.integration_mode != "builtin":
        raw_token = f"agt_secret_{uuid4().hex}"
        token_hash = sha256_text(raw_token)

    agent = Agent(
        public_id=public_id,
        project="概念验证演示",
        name=payload.name,
        owner="项目组",
        env="demo",
        framework=payload.framework,
        integration_mode=payload.integration_mode,
        endpoint=payload.endpoint.strip(),
        token_hash=token_hash,
        status="online" if payload.integration_mode == "builtin" else "offline",
        last_heartbeat=utcnow() if payload.integration_mode == "builtin" else None,
    )
    db.add(agent)
    db.flush()

    manifest = payload.model_dump()
    version = AgentVersion(
        agent_id=agent.id,
        version=payload.version,
        manifest_json=manifest,
        source_uri="form",
    )
    db.add(version)
    db.flush()
    agent.current_version_id = version.id

    for item in payload.tools:
        description = item.description.strip()
        db.add(
            Tool(
                agent_version_id=version.id,
                name=item.name,
                action_declared=item.action,
                target=item.target,
                schema_json={},
                desc_hash=sha256_text(description),
                description=description,
            )
        )

    for domain in payload.egress:
        db.add(
            DataEgress(
                agent_version_id=version.id,
                domain=domain.strip().lower(),
                max_data_level=3,
            )
        )

    instance = Instance(
        agent_id=agent.id,
        agent_version_id=version.id,
        env="demo",
        point_type="sdk",
        status="active",
    )
    db.add(instance)
    db.flush()

    external = payload.integration_mode != "builtin"
    for item in payload.tools:
        if external:
            state = "可强制" if item.action == "egress" else "可观察"
            evidence = (
                "外部 Agent 默认策略已发布，等待心跳确认"
                if item.action == "egress"
                else "外部 Agent 只读动作可观察"
            )
        else:
            state = "可观察" if item.action == "read" else "未接入"
            evidence = "新登记，等待运行实例与策略确认"
        db.add(
            Coverage(
                instance_id=instance.id,
                action=item.name,
                state=state,
                evidence=evidence,
            )
        )

    if external:
        db.add(
            Policy(
                agent_id=agent.id,
                name=f"{payload.integration_mode} 外部 Agent 基础策略",
                version=1,
                content_json=copy.deepcopy(DEFAULT_POLICY_CONTENT),
                state="published",
                created_at=utcnow(),
                published_at=utcnow(),
            )
        )

    db.commit()
    db.refresh(agent)
    detail = agent_detail(db, agent)
    if raw_token:
        # 一次性返回，平台只保存哈希；请配置到客户 Agent 的 SDK/网关
        detail["agent_token"] = raw_token
    return detail


@router.get("/{public_id}")
def get_agent_detail(public_id: str, db: Session = Depends(get_db)) -> dict:
    return agent_detail(db, get_agent(db, public_id))


@router.get("/{public_id}/coverage")
def get_coverage(public_id: str, db: Session = Depends(get_db)) -> dict:
    detail = agent_detail(db, get_agent(db, public_id))
    return {
        "agent": detail["public_id"],
        "coverage": detail["coverage"],
        "data_policy": detail["data_policy"],
    }


@router.post("/{public_id}/scan")
def run_scan(public_id: str, db: Session = Depends(get_db)) -> dict:
    agent = get_agent(db, public_id)
    version = latest_version(db, agent)
    if version is None:
        raise HTTPException(status_code=404, detail="Agent 缺少版本信息")
    if version.source_uri != "samples/kb_agent":
        raise HTTPException(
            status_code=400,
            detail="演示环境仅内置 kb-agent 样例源码，其他 Agent 暂不支持静态扫描",
        )
    findings = scan_version(db, version)
    return {
        "agent": agent.public_id,
        "version": version.version,
        "count": len(findings),
        "findings": [finding_dict(item) for item in findings],
        "note": "静态分析，不执行被扫代码；演示仓库中的密钥为虚构值",
    }


@router.get("/{public_id}/findings")
def list_findings(public_id: str, db: Session = Depends(get_db)) -> dict:
    agent = get_agent(db, public_id)
    version = latest_version(db, agent)
    if version is None:
        raise HTTPException(status_code=404, detail="Agent 缺少版本信息")
    findings = (
        db.query(Finding)
        .filter(Finding.agent_version_id == version.id)
        .order_by(Finding.id.asc())
        .all()
    )
    return {"count": len(findings), "findings": [finding_dict(item) for item in findings]}
