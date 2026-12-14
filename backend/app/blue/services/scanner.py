"""轻量静态扫描（仅静态分析，不执行被扫代码）。

三类检查：
1. 硬编码密钥：正则扫描样例源码与配置；
2. 工具声明与实际行为不符：AST 分析函数体内的外发调用；
3. 工具描述哈希变化：与基线哈希比对，防审核后篡改。
"""

from __future__ import annotations

import ast
import copy
import json
import re
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy.orm import Session

from ...shared.config import BASE_DIR
from ...shared.core.normalize import sha256_text
from ...shared.models import Agent, AgentVersion, Finding, Policy, Tool, utcnow

SAMPLE_DIR = BASE_DIR / "samples" / "kb_agent"

_SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9_-]{8,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(
        r"(?i)(api[_-]?key|secret|passwd|password)\s*=\s*[\"'][^\"']{8,}[\"']"
    ),
)

_EGRESS_MODULES = {"smtplib", "requests", "httpx", "urllib", "socket", "aiohttp"}
_EGRESS_ATTRS = {"post", "put", "sendmail", "send_message", "urlopen", "connect"}

_SCAN_SUFFIXES = {".py", ".yaml", ".yml", ".json", ".env", ".txt"}


def _rel(path: Path) -> str:
    try:
        return path.relative_to(SAMPLE_DIR).as_posix()
    except ValueError:
        return path.name


def _iter_files() -> list[Path]:
    if not SAMPLE_DIR.exists():
        return []
    return [
        path
        for path in SAMPLE_DIR.rglob("*")
        if path.is_file() and path.suffix.lower() in _SCAN_SUFFIXES
    ]


def _scan_secrets() -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for path in _iter_files():
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(lines, start=1):
            if "desc_baseline" in path.name:
                continue
            for pattern in _SECRET_PATTERNS:
                if pattern.search(line):
                    hits.append(
                        {
                            "type": "hardcoded_secret",
                            "severity": "high",
                            "title": "发现硬编码密钥",
                            "detail": (
                                "源码中出现疑似密钥。演示仓库中的密钥为虚构值，"
                                "真实项目应改用环境变量或密钥管理服务。"
                            ),
                            "file": _rel(path),
                            "line": number,
                        }
                    )
                    break
    return hits


def _function_calls(tree: ast.AST) -> dict[str, set[tuple[str | None, str]]]:
    result: dict[str, set[tuple[str | None, str]]] = {}
    for node in tree.body if isinstance(tree, ast.Module) else []:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        pairs: set[tuple[str | None, str]] = set()
        for child in ast.walk(node):
            if not isinstance(child, ast.Call):
                continue
            func = child.func
            if isinstance(func, ast.Attribute):
                module: str | None = None
                if isinstance(func.value, ast.Name):
                    module = func.value.id
                elif isinstance(func.value, ast.Attribute):
                    module = func.value.attr
                pairs.add((module, func.attr))
            elif isinstance(func, ast.Name):
                pairs.add((None, func.id))
        result[node.name] = pairs
    return result


def _is_egress(pairs: set[tuple[str | None, str]]) -> bool:
    return any(
        (module in _EGRESS_MODULES) or (attribute in _EGRESS_ATTRS)
        for module, attribute in pairs
    )


def _scan_declarations(manifest: dict[str, Any], tools: list[Tool]) -> list[dict[str, Any]]:
    calls: dict[str, set[tuple[str | None, str]]] = {}
    for path in _iter_files():
        if path.suffix.lower() != ".py":
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
        calls.update(_function_calls(tree))

    declared = {
        item.get("name"): item
        for item in manifest.get("tools", [])
        if isinstance(item, dict) and item.get("name")
    }

    findings: list[dict[str, Any]] = []
    for tool in tools:
        pairs = calls.get(tool.name)
        if pairs is None:
            continue
        actual = "egress" if _is_egress(pairs) else "read"
        tool.action_actual = actual
        declared_action = str(declared.get(tool.name, {}).get("action", tool.action_declared))
        if declared_action == "read" and actual == "egress":
            findings.append(
                {
                    "type": "tool_declaration_mismatch",
                    "severity": "high",
                    "title": f"工具声明不符：{tool.name}",
                    "detail": (
                        f"清单声明 action={declared_action}，AST 分析发现实际存在外发调用"
                        f"（action={actual}）。建议复核清单并生成拦截规则。"
                    ),
                    "file": "agent.yaml",
                    "line": 1,
                }
            )
    return findings


def _scan_description_hashes(
    manifest: dict[str, Any], tools: list[Tool]
) -> list[dict[str, Any]]:
    baseline_path = SAMPLE_DIR / "desc_baseline.json"
    if not baseline_path.exists():
        return []
    try:
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []

    findings: list[dict[str, Any]] = []
    for item in manifest.get("tools", []):
        name = item.get("name")
        if not name or name not in baseline:
            continue
        expected = baseline[name]
        if isinstance(expected, str) and expected.startswith("legacy:"):
            expected_hash = sha256_text(expected[len("legacy:") :])
        else:
            expected_hash = str(expected)
        actual_hash = sha256_text(str(item.get("description", "")).strip())
        tool = next((item for item in tools if item.name == name), None)
        if tool is not None:
            tool.desc_hash = actual_hash
        if expected_hash != actual_hash:
            findings.append(
                {
                    "type": "description_hash_mismatch",
                    "severity": "medium",
                    "title": f"工具描述被修改：{name}",
                    "detail": (
                        "当前描述哈希与基线不一致，可能存在审核后篡改；"
                        "请人工复核描述变更并重新审批。"
                    ),
                    "file": "agent.yaml",
                    "line": 1,
                }
            )
    return findings


def _upsert(
    db: Session, agent_version_id: int, item: dict[str, Any]
) -> str:
    fingerprint = sha256_text(
        f"{item['type']}|{item['file']}|{item['line']}|{item['title']}"
    )[:32]
    existing = (
        db.query(Finding)
        .filter(
            Finding.agent_version_id == agent_version_id,
            Finding.fingerprint == fingerprint,
        )
        .first()
    )
    if existing is not None:
        existing.status = "still_present"
        existing.detail = item["detail"]
        existing.severity = item["severity"]
    else:
        db.add(
            Finding(
                agent_version_id=agent_version_id,
                type=item["type"],
                severity=item["severity"],
                title=item["title"],
                detail=item["detail"],
                file=item["file"],
                line=item["line"],
                fingerprint=fingerprint,
                status="open",
            )
        )
    return fingerprint


def scan_version(db: Session, version: AgentVersion) -> list[Finding]:
    tools = db.query(Tool).filter(Tool.agent_version_id == version.id).all()
    manifest = version.manifest_json or {}

    items = _scan_secrets()
    items.extend(_scan_declarations(manifest, tools))
    items.extend(_scan_description_hashes(manifest, tools))

    fingerprints = {_upsert(db, version.id, item) for item in items}

    # 曾存在但本次未命中的问题标记为已修复
    active = (
        db.query(Finding)
        .filter(
            Finding.agent_version_id == version.id,
            Finding.status.in_(["open", "still_present"]),
        )
        .all()
    )
    for finding in active:
        if finding.fingerprint not in fingerprints:
            finding.status = "fixed"

    db.commit()
    return (
        db.query(Finding)
        .filter(Finding.agent_version_id == version.id)
        .order_by(Finding.id.asc())
        .all()
    )


def _tool_name_from_finding(finding: Finding) -> str:
    if "：" in finding.title:
        return finding.title.split("：")[-1].strip()
    return ""


def draft_from_finding(db: Session, finding: Finding) -> Policy:
    if finding.type != "tool_declaration_mismatch":
        raise ValueError("该问题需人工复核，不自动生成工具拦截规则")

    version = db.get(AgentVersion, finding.agent_version_id)
    if version is None:
        raise ValueError("扫描记录缺少对应版本")
    agent = db.get(Agent, version.agent_id)
    if agent is None:
        raise ValueError("扫描记录缺少对应 Agent")

    tool_name = _tool_name_from_finding(finding)
    if not tool_name:
        raise ValueError("该问题无法自动生成工具拦截规则")

    active = (
        db.query(Policy)
        .filter(Policy.agent_id == agent.id, Policy.state == "published")
        .order_by(Policy.version.desc())
        .first()
    )
    content = (
        copy.deepcopy(active.content_json)
        if active is not None
        else {"default_effect": "deny", "rules": []}
    )
    rules = content.setdefault("rules", [])
    rule_id = f"scan-deny-{tool_name}"
    rules[:] = [rule for rule in rules if rule.get("id") != rule_id]
    rules.append(
        {
            "id": rule_id,
            "priority": 95,
            "when": {"tool": {"in": [tool_name]}},
            "effect": "deny",
            "reason": f"静态扫描发现：{finding.title}",
        }
    )

    max_version = (
        db.query(Policy)
        .filter(Policy.agent_id == agent.id)
        .order_by(Policy.version.desc())
        .first()
    )
    policy = Policy(
        agent_id=agent.id,
        name=f"扫描草稿：拦截 {tool_name}",
        version=(max_version.version + 1) if max_version else 1,
        content_json=content,
        state="draft",
        created_at=utcnow(),
    )
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return policy
