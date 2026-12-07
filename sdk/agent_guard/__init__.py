"""Agent Security Guard SDK（演示版，在线决策）。

客户 Agent 在每次工具调用前调用 ToolGuard.call_tool：
- 平台 /api/sdk/decide 做在线决策；
- SDK 执行允许的动作，并通过 /api/events/ingest 上报结果；
- 拒绝或需审批时抛出异常，调用方不得执行工具。
"""

from .client import PlatformClient, PlatformError
from .guard import ApprovalRequired, GuardDenied, GuardResult, ToolGuard

__all__ = [
    "ApprovalRequired",
    "GuardDenied",
    "GuardResult",
    "PlatformClient",
    "PlatformError",
    "ToolGuard",
]
