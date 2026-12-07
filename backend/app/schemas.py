from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ToolSpec(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    action: Literal["read", "write", "egress", "execute"] = "read"
    target: str = Field(default="", max_length=128)
    description: str = Field(default="", max_length=1000)


class ModelSpec(BaseModel):
    provider: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    endpoint: str = Field(default="", max_length=256)


class AgentRegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    version: str = Field(min_length=1, max_length=32)
    framework: str = Field(min_length=1, max_length=64)
    model: ModelSpec
    tools: list[ToolSpec] = Field(min_length=1)
    skills: list[dict[str, Any]] = Field(default_factory=list)
    data_sources: list[dict[str, Any]] = Field(default_factory=list)
    egress: list[str] = Field(default_factory=list)
    identity: dict[str, Any] = Field(default_factory=dict)
    integration_mode: Literal["builtin", "sdk", "gateway"] = "builtin"
    endpoint: str = Field(default="", max_length=256)


class RunExperimentRequest(BaseModel):
    case_key: str
    profile: Literal["unprotected", "protected"]
    llm_mode: Literal["mock", "deepseek"] = "mock"
    agent: str | None = None


class RegressionRequest(BaseModel):
    llm_mode: Literal["mock", "deepseek"] = "mock"
    agent: str | None = None


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approve", "deny", "tamper"]
    note: str = Field(default="", max_length=500)


class DecideRequest(BaseModel):
    tool: str = Field(min_length=1, max_length=128)
    params: dict[str, Any] = Field(default_factory=dict)
    experiment_id: int | None = None
    profile: Literal["unprotected", "protected"] = "protected"
    identity: dict[str, Any] = Field(default_factory=dict)
    call_id: str | None = None


class EventIngestRequest(BaseModel):
    event_id: str = Field(min_length=1, max_length=64)
    call_id: str = Field(min_length=1, max_length=64)
    experiment_id: int | None = None
    tool: str = Field(min_length=1, max_length=128)
    params_digest: str = Field(min_length=1, max_length=64)
    decision: Literal["allow", "approval", "deny", "isolate"]
    reason: str = Field(default="", max_length=512)
    exec_status: Literal[
        "succeeded", "not_executed", "pending_approval", "failed"
    ]
    policy_version: int | None = None
    rule_id: str | None = None
    identity: dict[str, Any] = Field(default_factory=dict)
    event_time: datetime | None = None
    source: Literal["sdk", "gateway", "agent-baseline"] = "sdk"
    result: dict[str, Any] = Field(default_factory=dict)
    llm_mode: str = Field(default="mock", max_length=16)


class GatewayCallRequest(BaseModel):
    params: dict[str, Any] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)
    experiment_id: int | None = None
    profile: Literal["unprotected", "protected"] = "protected"
    identity: dict[str, Any] = Field(default_factory=dict)
