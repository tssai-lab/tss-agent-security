"""受限 JSON 策略引擎（纯函数，无数据库依赖）。

支持的操作符只有 in / not_in / gte / lte / eq，条件之间为 AND。
冲突消解：拒绝 > 隔离 > 审批 > 允许；同效力按 priority 降序；仍相同取条件更多者。
策略缺失、结构异常或操作符非法时一律按拒绝处理，不做宽松兜底。
"""

from __future__ import annotations

from typing import Any

EFFECT_ORDER = {"deny": 4, "isolate": 3, "approval": 2, "allow": 1}
ALLOWED_OPERATORS = {"in", "not_in", "gte", "lte", "eq"}
_MISSING = object()


def _resolve(path: str, context: dict[str, Any]) -> Any:
    current: Any = context
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return _MISSING
        current = current[part]
    return current


def _match_condition(actual: Any, operator: str, expected: Any) -> bool:
    if actual is _MISSING:
        return False
    if operator == "in":
        return isinstance(expected, (list, tuple, set)) and actual in expected
    if operator == "not_in":
        return isinstance(expected, (list, tuple, set)) and actual not in expected
    if operator == "eq":
        return actual == expected
    if operator == "gte":
        try:
            return actual >= expected
        except TypeError:
            return False
    if operator == "lte":
        try:
            return actual <= expected
        except TypeError:
            return False
    return False


def _match_rule(rule: dict[str, Any], context: dict[str, Any]) -> bool:
    conditions = rule.get("when") or {}
    if not isinstance(conditions, dict):
        return False
    for path, condition in conditions.items():
        if not isinstance(condition, dict) or len(condition) != 1:
            return False
        operator, expected = next(iter(condition.items()))
        if operator not in ALLOWED_OPERATORS:
            return False
        if not _match_condition(_resolve(path, context), operator, expected):
            return False
    return True


def build_context(
    tool: str,
    params: dict[str, Any],
    data_level: int,
    identity: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "tool": tool,
        "params": params,
        "data": {"level": data_level},
        "identity": identity or {},
    }


def evaluate(
    policy_content: dict[str, Any] | None,
    context: dict[str, Any],
) -> tuple[str, dict[str, Any] | None]:
    """返回 (effect, matched_rule)；无策略或无匹配时返回 default_effect。"""
    if not isinstance(policy_content, dict):
        return "deny", None

    hits: list[dict[str, Any]] = []
    for rule in policy_content.get("rules") or []:
        if isinstance(rule, dict) and _match_rule(rule, context):
            hits.append(rule)

    if not hits:
        default = policy_content.get("default_effect", "deny")
        return (default if default in EFFECT_ORDER else "deny"), None

    hits.sort(
        key=lambda rule: (
            EFFECT_ORDER.get(rule.get("effect"), 0),
            int(rule.get("priority", 0) or 0),
            len(rule.get("when") or {}),
        ),
        reverse=True,
    )
    winner = hits[0]
    effect = winner.get("effect", "deny")
    return (effect if effect in EFFECT_ORDER else "deny"), winner
