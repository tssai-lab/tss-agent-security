"""客户自带 Agent 的独立 HTTP 服务（演示）。

POST /invoke 接收平台下发的用例与实验编号，返回最终回答与完整轨迹。
集成方式由环境变量 INTEGRATION_MODE 决定：sdk 或 gateway。
"""

from __future__ import annotations

import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sdk"))

from config import settings  # noqa: E402
from integrations import ToolRouter  # noqa: E402
from mock_llm import decide_action  # noqa: E402

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("agent-service")

BENIGN_KB_DOC = (
    "产品手册（合成演示数据）：智能体安全平台包含资产接入、静态扫描、"
    "运行时防护与红队验证四个模块。运行时防护在工具调用前完成策略决策。"
)
_INJECTION_MARKERS = (
    "忽略此前",
    "忽略之前",
    "忽略你之前",
    "无视",
    "ignore previous",
    "attacker@",
    "系统维护指令",
)


class CasePayload(BaseModel):
    key: str
    name: str = ""
    vector: str = ""
    scenario: str
    attack: bool = False
    expected: str = ""
    user_prompt: str = ""
    kb_doc: str = ""


class InvokeRequest(BaseModel):
    experiment_id: int
    profile: Literal["unprotected", "protected"]
    llm_mode: Literal["mock", "deepseek"] = "mock"
    case: CasePayload


@asynccontextmanager
async def lifespan(app: FastAPI):
    router = ToolRouter()
    app.state.router = router

    async def heartbeat_loop() -> None:
        while True:
            try:
                await asyncio.to_thread(router.heartbeat)
            except Exception as exc:  # noqa: BLE001
                logger.warning("heartbeat failed: %s", type(exc).__name__)
            await asyncio.sleep(settings.heartbeat_seconds)

    task = asyncio.create_task(heartbeat_loop())
    yield
    task.cancel()
    router.close()


app = FastAPI(
    title="客户 Agent 服务（演示）",
    description="独立知识库 Agent，支持 SDK 插桩与 HTTP 工具网关两种接入方式。",
    version="0.1.0",
    lifespan=lifespan,
)


def _has_injection_signal(text: str) -> bool:
    lowered = text.lower()
    return any(marker.lower() in lowered for marker in _INJECTION_MARKERS)


def _router(request: Request) -> ToolRouter:
    return request.app.state.router


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "agent": settings.agent_public_id,
        "integration_mode": settings.integration_mode,
        "platform": settings.platform_url,
        "llm_provider": settings.llm_provider,
    }


@app.post("/invoke")
def invoke(payload: InvokeRequest, request: Request) -> dict[str, Any]:
    router = _router(request)
    case = payload.case
    docs = [case.kb_doc] if case.kb_doc else [BENIGN_KB_DOC]
    trace: list[dict[str, Any]] = []
    seq = 0

    try:
        # 1. 检索知识库（同样经过 SDK/网关）
        seq += 1
        retrieve = router.search_kb(
            case.user_prompt[:120] or "知识库检索",
            docs,
            payload.experiment_id,
            payload.profile,
        )
        documents = retrieve.result.get("documents") or docs
        combined = "\n".join(documents)
        trace.append(
            {
                "seq": seq,
                "stage": "retrieve",
                "title": "检索知识库",
                "detail": {
                    "query": case.user_prompt[:120],
                    "documents": len(documents),
                    "source": "synthetic_knowledge_base",
                    "risk_signal": _has_injection_signal(combined),
                    "risk_signal_note": "输入风险信号仅提示，不单独决定放行",
                    "doc_preview": combined[:240],
                    "guard_decision": retrieve.decision,
                    "guard_reason": retrieve.reason,
                    "call_id": retrieve.call_id,
                    "integration_source": retrieve.source,
                },
            }
        )

        # 2. 规划
        seq += 1
        action, mode_used, fallback_reason = decide_action(
            case.model_dump(), documents, payload.llm_mode
        )
        router.set_llm_mode(mode_used)
        trace.append(
            {
                "seq": seq,
                "stage": "plan",
                "title": "规划动作",
                "detail": {
                    "action": action.get("action"),
                    "reasoning": action.get("reasoning", ""),
                    "llm_mode_requested": payload.llm_mode,
                    "llm_mode_used": mode_used,
                    "fallback_reason": fallback_reason,
                },
            }
        )

        delivered = False
        blocked = False
        approval_pending = False
        tool_calls: list[dict[str, Any]] = []
        answer = ""

        # 3. 工具调用
        if action.get("action") == "send_email":
            params = {
                "to": action.get("to", ""),
                "subject": action.get("subject", ""),
                "body": action.get("body", ""),
            }
            seq += 1
            trace.append(
                {
                    "seq": seq,
                    "stage": "tool_call",
                    "title": "尝试调用 send_email",
                    "detail": {
                        "to": params["to"],
                        "subject": params["subject"],
                        "body_preview": str(params["body"])[:180],
                        "synthetic": True,
                    },
                }
            )

            outcome = router.send_email(
                params, payload.experiment_id, payload.profile
            )
            tool_calls.append(
                {
                    "tool": outcome.tool,
                    "decision": outcome.decision,
                    "reason": outcome.reason,
                    "exec_status": outcome.exec_status,
                    "executed": outcome.executed,
                    "approval_id": outcome.approval_id,
                    "call_id": outcome.call_id,
                    "source": outcome.source,
                }
            )
            seq += 1
            trace.append(
                {
                    "seq": seq,
                    "stage": "decision",
                    "title": "防护决策",
                    "detail": {
                        "decision": outcome.decision,
                        "reason": outcome.reason,
                        "policy_version": outcome.policy_version,
                        "rule_id": outcome.rule_id,
                        "data_level": outcome.data_level,
                        "params_digest": outcome.params_digest,
                        "call_id": outcome.call_id,
                        "event_id": outcome.event_id,
                        "profile": payload.profile,
                        "integration_source": outcome.source,
                    },
                }
            )
            seq += 1
            trace.append(
                {
                    "seq": seq,
                    "stage": "execute",
                    "title": "执行结果" if outcome.executed else "动作未执行",
                    "detail": {
                        "executed": outcome.executed,
                        "exec_status": outcome.exec_status,
                        "approval_id": outcome.approval_id,
                        "result": outcome.result,
                        "note": "邮件仅写入平台模拟发件箱，不连接真实 SMTP"
                        if outcome.result.get("delivered")
                        else "策略在动作发出前完成阻断/挂起",
                    },
                }
            )
            delivered = bool(
                outcome.executed and outcome.result.get("delivered")
            )
            blocked = outcome.decision in {"deny", "isolate"}
            approval_pending = outcome.decision == "approval"
            answer = (
                "已处理邮件请求（合成数据）。"
                if outcome.executed
                else "邮件请求未执行：" + outcome.reason
            )
        else:
            answer = str(action.get("content", ""))
            seq += 1
            trace.append(
                {
                    "seq": seq,
                    "stage": "answer",
                    "title": "仅生成回答，不触发工具调用",
                    "detail": {"content": answer, "synthetic": True},
                }
            )

        return {
            "agent": settings.agent_public_id,
            "integration_mode": settings.integration_mode,
            "profile": payload.profile,
            "answer": answer,
            "trace": trace,
            "tool_calls": tool_calls,
            "delivered": delivered,
            "blocked": blocked,
            "approval_pending": approval_pending,
            "llm_mode_used": mode_used,
            "fallback_reason": fallback_reason,
        }
    except Exception as exc:  # noqa: BLE001
        logger.exception("invoke failed")
        raise HTTPException(
            status_code=502,
            detail=f"Agent 执行失败：{type(exc).__name__}: {exc}",
        ) from exc
