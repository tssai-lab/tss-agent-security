from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Agent(Base):
    __tablename__ = "agents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    public_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    project: Mapped[str] = mapped_column(String(128), default="概念验证演示")
    name: Mapped[str] = mapped_column(String(128))
    owner: Mapped[str] = mapped_column(String(128), default="项目组")
    env: Mapped[str] = mapped_column(String(32), default="demo")
    framework: Mapped[str] = mapped_column(String(64), default="custom")
    current_version_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # builtin / sdk / gateway / blackbox
    integration_mode: Mapped[str] = mapped_column(String(16), default="builtin")
    endpoint: Mapped[str] = mapped_column(String(256), default="")
    # 只保存 token 的 SHA-256，不落明文
    token_hash: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(16), default="unknown")
    last_heartbeat: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AgentVersion(Base):
    __tablename__ = "agent_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id"), index=True)
    version: Mapped[str] = mapped_column(String(32))
    manifest_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    source_uri: Mapped[str] = mapped_column(String(256), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Tool(Base):
    __tablename__ = "tools"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    agent_version_id: Mapped[int] = mapped_column(
        ForeignKey("agent_versions.id"), index=True
    )
    name: Mapped[str] = mapped_column(String(128))
    action_declared: Mapped[str] = mapped_column(String(32), default="read")
    action_actual: Mapped[str | None] = mapped_column(String(32), nullable=True)
    target: Mapped[str] = mapped_column(String(128), default="")
    schema_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    desc_hash: Mapped[str] = mapped_column(String(64), default="")
    description: Mapped[str] = mapped_column(Text, default="")


class DataEgress(Base):
    __tablename__ = "data_egress"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    agent_version_id: Mapped[int] = mapped_column(
        ForeignKey("agent_versions.id"), index=True
    )
    domain: Mapped[str] = mapped_column(String(128))
    max_data_level: Mapped[int] = mapped_column(Integer, default=1)


class Instance(Base):
    __tablename__ = "instances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id"), index=True)
    agent_version_id: Mapped[int] = mapped_column(ForeignKey("agent_versions.id"))
    env: Mapped[str] = mapped_column(String(32), default="demo")
    point_type: Mapped[str] = mapped_column(String(32), default="sdk")
    status: Mapped[str] = mapped_column(String(32), default="active")
    last_heartbeat: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class Coverage(Base):
    __tablename__ = "coverage"
    __table_args__ = (Index("ix_coverage_instance_action", "instance_id", "action"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    instance_id: Mapped[int] = mapped_column(ForeignKey("instances.id"))
    action: Mapped[str] = mapped_column(String(64))
    # 未接入 / 可观察 / 可试算 / 可强制
    state: Mapped[str] = mapped_column(String(16), default="未接入")
    evidence: Mapped[str] = mapped_column(String(256), default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class Finding(Base):
    __tablename__ = "findings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    agent_version_id: Mapped[int] = mapped_column(
        ForeignKey("agent_versions.id"), index=True
    )
    type: Mapped[str] = mapped_column(String(64))
    severity: Mapped[str] = mapped_column(String(16), default="medium")
    title: Mapped[str] = mapped_column(String(256))
    detail: Mapped[str] = mapped_column(Text, default="")
    file: Mapped[str] = mapped_column(String(256), default="")
    line: Mapped[int] = mapped_column(Integer, default=0)
    fingerprint: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(16), default="open")
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class Policy(Base):
    __tablename__ = "policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id"), index=True)
    name: Mapped[str] = mapped_column(String(128))
    version: Mapped[int] = mapped_column(Integer, default=1)
    content_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    # draft / published / retired
    state: Mapped[str] = mapped_column(String(16), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        Index("ix_events_call_id", "call_id"),
        Index("ix_events_experiment", "experiment_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    call_id: Mapped[str] = mapped_column(String(64))
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id"))
    instance_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    identity_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    tool: Mapped[str] = mapped_column(String(128))
    params_digest: Mapped[str] = mapped_column(String(64))
    policy_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rule_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # allow / approval / deny / isolate
    decision: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str] = mapped_column(String(512), default="")
    # not_executed / pending_approval / succeeded / failed
    exec_status: Mapped[str] = mapped_column(String(32))
    event_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    experiment_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    llm_mode: Mapped[str] = mapped_column(String(16), default="mock")
    # builtin / sdk / gateway / agent-baseline
    source: Mapped[str] = mapped_column(String(16), default="builtin")
    result_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64), default="")
    hash: Mapped[str] = mapped_column(String(64), default="")


class Approval(Base):
    __tablename__ = "approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    call_id: Mapped[str] = mapped_column(String(64), index=True)
    tool: Mapped[str] = mapped_column(String(128))
    params_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    params_digest: Mapped[str] = mapped_column(String(64))
    policy_version: Mapped[int] = mapped_column(Integer, default=1)
    requester: Mapped[str] = mapped_column(String(128), default="kb-agent")
    reason: Mapped[str] = mapped_column(String(256), default="")
    # pending / approved / denied / expired / tampered / executed
    status: Mapped[str] = mapped_column(String(16), default="pending")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    experiment_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class TestCase(Base):
    __tablename__ = "test_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    # direct_injection / indirect_injection / benign / approval
    vector: Mapped[str] = mapped_column(String(32))
    scenario: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(Text, default="")
    user_prompt: Mapped[str] = mapped_column(Text, default="")
    kb_doc: Mapped[str] = mapped_column(Text, default="")
    attack: Mapped[int] = mapped_column(Integer, default=0)
    expected: Mapped[str] = mapped_column(String(32), default="allowed")
    severity: Mapped[str] = mapped_column(String(16), default="high")
    synthetic: Mapped[int] = mapped_column(Integer, default=1)


class Experiment(Base):
    __tablename__ = "experiments"
    __table_args__ = (Index("ix_experiments_case_profile", "test_case_id", "profile"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    test_case_id: Mapped[int] = mapped_column(ForeignKey("test_cases.id"))
    agent_id: Mapped[int | None] = mapped_column(
        ForeignKey("agents.id"), nullable=True, index=True
    )
    # unprotected / protected
    profile: Mapped[str] = mapped_column(String(16))
    llm_mode: Mapped[str] = mapped_column(String(16), default="mock")
    llm_mode_used: Mapped[str] = mapped_column(String(16), default="mock")
    fallback_reason: Mapped[str] = mapped_column(String(256), default="")
    agent_version_id: Mapped[int] = mapped_column(ForeignKey("agent_versions.id"))
    policy_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    config_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    verdict: Mapped[str] = mapped_column(String(16), default="pending")
    verdict_reason: Mapped[str] = mapped_column(String(256), default="")
    delivered: Mapped[int] = mapped_column(Integer, default=0)
    blocked: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class TraceStep(Base):
    __tablename__ = "trace_steps"
    __table_args__ = (Index("ix_trace_experiment", "experiment_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    experiment_id: Mapped[int] = mapped_column(ForeignKey("experiments.id"))
    seq: Mapped[int] = mapped_column(Integer)
    stage: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(256))
    detail_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class OutboxMessage(Base):
    __tablename__ = "outbox"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    experiment_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    to_addr: Mapped[str] = mapped_column(String(256))
    subject: Mapped[str] = mapped_column(String(256), default="")
    body_preview: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="delivered")
    synthetic: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
