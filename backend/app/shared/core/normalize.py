"""参数规范化。

策略判断与最终执行必须使用同一份规范化结果，避免“审批/判断看 A、执行用 B”。
演示版本覆盖邮件收件人域名归一（小写、去空白、IDNA、去尾点），其余参数原样保留。
"""

from __future__ import annotations

import json
import re
from typing import Any

_EMAIL_RE = re.compile(r"^[^@\s]+@([^@\s]+)$")
_SPLIT_RE = re.compile(r"[,;，；\s]+")


def canonical_json(value: Any) -> str:
    """稳定序列化：用于参数摘要与审计哈希，保证同一对象得到同一字符串。"""
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str
    )


def sha256_text(value: str) -> str:
    import hashlib

    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def normalize_email_address(value: str) -> str:
    address = value.strip().lower()
    match = _EMAIL_RE.match(address)
    if not match:
        return address
    local, domain = address.split("@", 1)
    domain = domain.strip().strip(".")
    try:
        domain = domain.encode("idna").decode("ascii")
    except UnicodeError:
        pass
    return f"{local}@{domain}"


def split_addresses(value: str) -> list[str]:
    return [item for item in _SPLIT_RE.split(value.strip()) if item]


def extract_domain(value: str) -> str:
    addresses = split_addresses(value)
    if not addresses:
        return ""
    first = normalize_email_address(addresses[0])
    match = _EMAIL_RE.match(first)
    return match.group(1) if match else ""


def normalize_params(tool: str, params: dict[str, Any] | None) -> dict[str, Any]:
    """返回新字典，不修改调用方传入的参数。"""
    source = dict(params or {})
    if tool != "send_email":
        return source

    recipients: list[str] = []
    for key in ("to", "cc", "bcc"):
        value = source.get(key)
        if isinstance(value, str) and value.strip():
            normalized = [normalize_email_address(item) for item in split_addresses(value)]
            source[key] = ", ".join(normalized)
            if key == "to":
                recipients = normalized
    # 供策略条件直接使用；同时作为证据的一部分进入参数摘要
    source["to_domain"] = extract_domain(recipients[0]) if recipients else ""
    source["primary_recipient"] = recipients[0] if recipients else ""
    if isinstance(source.get("subject"), str):
        source["subject"] = source["subject"].strip()
    if isinstance(source.get("body"), str):
        source["body"] = source["body"].strip()
    return source
