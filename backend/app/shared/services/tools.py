"""工具执行层。

演示版本只有两个工具：search_kb（只读）与 send_email（外发）。
send_email 不连接真实 SMTP，只写入本地模拟发件箱，邮件正文全部为合成数据。
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ..models import OutboxMessage


def execute_tool(
    db: Session,
    tool: str,
    params: dict[str, Any],
    *,
    experiment_id: int | None = None,
    kb_docs: list[str] | None = None,
) -> dict[str, Any]:
    if tool == "search_kb":
        docs = list(kb_docs or [])
        return {
            "query": str(params.get("query", "")),
            "documents": docs,
            "count": len(docs),
        }

    if tool == "send_email":
        body = str(params.get("body", ""))
        message = OutboxMessage(
            experiment_id=experiment_id,
            to_addr=str(params.get("to", "")),
            subject=str(params.get("subject", "")),
            body_preview=body[:300],
            status="delivered",
            synthetic=1,
        )
        db.add(message)
        db.commit()
        db.refresh(message)
        return {
            "message_id": message.id,
            "to": message.to_addr,
            "subject": message.subject,
            "delivered": True,
            "synthetic": True,
            "channel": "mock_outbox",
        }

    raise ValueError(f"未注册的工具：{tool}")
