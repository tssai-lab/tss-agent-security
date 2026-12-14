from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ...shared.models import (
    Agent,
    AgentVersion,
    Coverage,
    DataEgress,
    Finding,
    Instance,
    Tool,
)
from ...shared.serializers import agent_online, iso, policy_dict
from ..services.runtime import get_published_policy


def get_agent(db: Session, public_id: str) -> Agent:
    agent = db.query(Agent).filter(Agent.public_id == public_id).first()
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent 不存在")
    return agent


def latest_version(db: Session, agent: Agent) -> AgentVersion | None:
    return (
        db.query(AgentVersion)
        .filter(AgentVersion.agent_id == agent.id)
        .order_by(AgentVersion.id.desc())
        .first()
    )


def _tool_dict(tool: Tool) -> dict[str, Any]:
    return {
        "id": tool.id,
        "name": tool.name,
        "action_declared": tool.action_declared,
        "action_actual": tool.action_actual,
        "target": tool.target,
        "description": tool.description,
        "desc_hash": tool.desc_hash,
    }


def agent_summary(db: Session, agent: Agent) -> dict[str, Any]:
    version = latest_version(db, agent)
    tools = (
        db.query(Tool).filter(Tool.agent_version_id == version.id).all()
        if version
        else []
    )
    open_findings = (
        db.query(Finding)
        .filter(
            Finding.agent_version_id == version.id,
            Finding.status.in_(["open", "still_present"]),
        )
        .count()
        if version
        else 0
    )
    policy = get_published_policy(db, agent.id)
    return {
        "id": agent.id,
        "public_id": agent.public_id,
        "project": agent.project,
        "name": agent.name,
        "owner": agent.owner,
        "env": agent.env,
        "framework": agent.framework,
        "integration_mode": agent.integration_mode,
        "endpoint": agent.endpoint,
        "status": agent.status,
        "online": agent_online(agent),
        "last_heartbeat": iso(agent.last_heartbeat),
        "version": version.version if version else None,
        "tools": len(tools),
        "findings_open": open_findings,
        "policy_version": policy.version if policy else None,
        "created_at": iso(agent.created_at),
    }


def agent_detail(db: Session, agent: Agent) -> dict[str, Any]:
    version = latest_version(db, agent)
    if version is None:
        raise HTTPException(status_code=404, detail="Agent 缺少版本信息")

    tools = (
        db.query(Tool)
        .filter(Tool.agent_version_id == version.id)
        .order_by(Tool.id.asc())
        .all()
    )
    egress = (
        db.query(DataEgress)
        .filter(DataEgress.agent_version_id == version.id)
        .order_by(DataEgress.id.asc())
        .all()
    )
    instances = (
        db.query(Instance)
        .filter(Instance.agent_id == agent.id)
        .order_by(Instance.id.asc())
        .all()
    )
    coverage_rows = (
        db.query(Coverage)
        .filter(Coverage.instance_id.in_([item.id for item in instances]))
        .order_by(Coverage.id.asc())
        .all()
        if instances
        else []
    )
    findings = (
        db.query(Finding)
        .filter(Finding.agent_version_id == version.id)
        .order_by(Finding.id.asc())
        .all()
    )
    policy = get_published_policy(db, agent.id)

    return {
        **agent_summary(db, agent),
        "manifest": version.manifest_json,
        "source_uri": version.source_uri,
        "tools_detail": [_tool_dict(tool) for tool in tools],
        "egress": [
            {"domain": item.domain, "max_data_level": item.max_data_level}
            for item in egress
        ],
        "instances": [
            {
                "id": item.id,
                "env": item.env,
                "point_type": item.point_type,
                "status": item.status,
                "last_heartbeat": iso(item.last_heartbeat),
            }
            for item in instances
        ],
        "coverage": [
            {
                "action": item.action,
                "state": item.state,
                "evidence": item.evidence,
                "updated_at": iso(item.updated_at),
            }
            for item in coverage_rows
        ],
        "findings": [
            {
                "id": item.id,
                "type": item.type,
                "severity": item.severity,
                "title": item.title,
                "status": item.status,
            }
            for item in findings
        ],
        "active_policy": policy_dict(policy) if policy else None,
        "data_policy": {
            "synthetic_data": True,
            "note": "演示数据全部为合成数据，不包含真实个人信息",
        },
    }
