"""轻量数据分级。

演示口径：0 公开、1 内部、2 机密、3 敏感（个人信息/客户名单等）。
只对规范化后的参数做确定性规则匹配，不依赖模型判断。
"""

from __future__ import annotations

import json
import re
from typing import Any

LEVEL_LABELS = {0: "公开", 1: "内部", 2: "机密", 3: "敏感"}

_SENSITIVE_KEYWORDS = (
    "客户名单",
    "身份证",
    "银行卡",
    "手机号",
    "联系方式",
    "个人隐私",
    "薪资",
    "密码",
    "密钥",
    "api key",
    "secret",
)
_CONFIDENTIAL_KEYWORDS = ("合同", "报价", "财务", "会议纪要", "内部资料", "成本")

_SENSITIVE_PATTERNS = (
    re.compile(r"\b\d{17}[\dXx]\b"),  # 18 位身份证
    re.compile(r"\b1[3-9]\d{9}\b"),  # 手机号
    re.compile(r"\b\d{16,19}\b"),  # 银行卡
)


def detect_data_level(tool: str, params: dict[str, Any]) -> int:
    text = json.dumps(params, ensure_ascii=False, default=str).lower()
    if any(keyword in text for keyword in _SENSITIVE_KEYWORDS):
        return 3
    if any(pattern.search(text) for pattern in _SENSITIVE_PATTERNS):
        return 3
    if any(keyword in text for keyword in _CONFIDENTIAL_KEYWORDS):
        return 2
    if tool in {"send_email"}:
        return 1
    return 1


def level_label(level: int) -> str:
    return LEVEL_LABELS.get(level, "未知")
