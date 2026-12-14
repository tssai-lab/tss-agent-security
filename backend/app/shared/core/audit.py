"""审计哈希链。

事件按写入顺序串成哈希链：hash = sha256(prev_hash | canonical_event_payload)。
任何一条事件被篡改，后续校验都会失败。演示版本用进程内锁串行化写入。
"""

from __future__ import annotations

import threading
from typing import Any

from .normalize import canonical_json, sha256_text

GENESIS_HASH = "GENESIS"
_write_lock = threading.Lock()


def compute_event_hash(prev_hash: str, payload: dict[str, Any]) -> str:
    return sha256_text(prev_hash + "|" + canonical_json(payload))


def verify_chain(records: list[dict[str, Any]]) -> dict[str, Any]:
    """records 需按写入顺序包含 event_id、prev_hash、hash 与参与哈希的 payload。"""
    prev = GENESIS_HASH
    for index, record in enumerate(records):
        if record.get("prev_hash") != prev:
            return {
                "valid": False,
                "checked": index,
                "broken_at": record.get("event_id"),
                "reason": "prev_hash 与上一条记录不连续",
            }
        payload = record.get("payload", {})
        expected = compute_event_hash(prev, payload)
        if expected != record.get("hash"):
            return {
                "valid": False,
                "checked": index,
                "broken_at": record.get("event_id"),
                "reason": "事件内容与哈希不一致",
            }
        prev = record["hash"]
    return {"valid": True, "checked": len(records), "broken_at": None, "reason": ""}


def locked() -> threading.Lock:
    return _write_lock
