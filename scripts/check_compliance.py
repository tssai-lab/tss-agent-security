#!/usr/bin/env python
"""一键合规自检（仅用标准库）。

检查项：
1. 必需文件是否存在；
2. .gitignore 是否覆盖密钥与运行产物；
3. 源码中是否存在疑似真实密钥 / 真实邮箱域；
4. 是否使用 eval/exec 等高风险动态执行；
5. 直接依赖的许可证是否在允许清单内；
6. 合成数据与审计/测试等合规标记是否存在。

退出码：0 通过（可含警告），1 存在失败项。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"

REQUIRED_FILES = [
    ROOT / "LICENSE",
    ROOT / "README.md",
    ROOT / "THIRD_PARTY_NOTICES.md",
    ROOT / "docs" / "compliance.md",
    ROOT / "docs" / "architecture.md",
    ROOT / "docs" / "demo-script.md",
    ROOT / "docs" / "roadmap.md",
    BACKEND / "requirements.txt",
    BACKEND / ".env.example",
    BACKEND / "tests" / "test_core.py",
    ROOT / "agent-service" / "main.py",
    ROOT / "agent-service" / "requirements.txt",
    ROOT / "agent-service" / ".env.example",
    ROOT / "agent-service" / "env.gateway.example",
    ROOT / "agent-service" / "README.md",
    ROOT / "sdk" / "agent_guard" / "__init__.py",
    ROOT / "sdk" / "agent_guard" / "client.py",
    ROOT / "sdk" / "agent_guard" / "guard.py",
    ROOT / "sdk" / "requirements.txt",
    ROOT / "sdk" / "README.md",
    ROOT / "scripts" / "smoke_external.py",
    FRONTEND / "package.json",
    FRONTEND / "package-lock.json",
]

SCAN_DIRS = [
    BACKEND / "app",
    BACKEND / "tests",
    BACKEND / "samples",
    ROOT / "agent-service",
    ROOT / "sdk",
    FRONTEND / "src",
    ROOT / "scripts",
]
SCAN_SUFFIXES = {".py", ".ts", ".vue", ".js", ".json", ".yaml", ".yml", ".example"}
SKIP_PARTS = {"node_modules", "dist", "data", ".venv", "__pycache__"}

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN (RSA |EC )?PRIVATE KEY-----"),
]
ALLOW_MARKERS = ("demo", "not-a-real", "fake", "example", "placeholder", "test")

REAL_EMAIL_PATTERN = re.compile(r"@(gmail\.com|qq\.com|163\.com|outlook\.com)", re.I)
DANGEROUS_PATTERN = re.compile(r"\b(eval|exec)\s*\(")

PY_LICENSES = {
    "fastapi": "MIT",
    "uvicorn": "BSD-3-Clause",
    "sqlalchemy": "MIT",
    "pydantic": "MIT",
    "pydantic-settings": "MIT",
    "pyyaml": "MIT",
    "openai": "Apache-2.0",
    "httpx": "BSD-3-Clause",
    "pytest": "MIT",
}
NODE_LICENSES = {
    "vue": "MIT",
    "vue-router": "MIT",
    "element-plus": "MIT",
    "@element-plus/icons-vue": "MIT",
    "echarts": "Apache-2.0",
    "vite": "MIT",
    "@vitejs/plugin-vue": "MIT",
    "typescript": "Apache-2.0",
    "vue-tsc": "MIT",
    "@types/node": "MIT",
}
ALLOWED_LICENSES = {"MIT", "Apache-2.0", "BSD-3-Clause", "BSD-2-Clause", "ISC"}

failures: list[str] = []
warnings: list[str] = []


def ok(message: str) -> None:
    print(f"[PASS] {message}")


def warn(message: str) -> None:
    warnings.append(message)
    print(f"[WARN] {message}")


def fail(message: str) -> None:
    failures.append(message)
    print(f"[FAIL] {message}")


def iter_source_files():
    for base in SCAN_DIRS:
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if any(part in SKIP_PARTS for part in path.parts):
                continue
            if path.suffix.lower() not in SCAN_SUFFIXES:
                continue
            if path.name == ".env":
                continue
            yield path


def check_required_files() -> None:
    missing = [path for path in REQUIRED_FILES if not path.exists()]
    if missing:
        for path in missing:
            fail(f"缺少必需文件：{path.relative_to(ROOT)}")
    else:
        ok(f"必需文件齐全（{len(REQUIRED_FILES)} 项）")


def check_gitignore() -> None:
    path = ROOT / ".gitignore"
    if not path.exists():
        fail("缺少 .gitignore")
        return
    text = path.read_text(encoding="utf-8")
    required = [".env", "node_modules", "*.db"]
    missing = [item for item in required if item not in text]
    if missing:
        fail(f".gitignore 未覆盖：{', '.join(missing)}")
    else:
        ok(".gitignore 覆盖密钥、依赖与数据库文件")


def check_secrets() -> None:
    hits: list[str] = []
    for path in iter_source_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            for pattern in SECRET_PATTERNS:
                match = pattern.search(line)
                if not match:
                    continue
                lowered = match.group(0).lower()
                if any(marker in lowered for marker in ALLOW_MARKERS):
                    continue
                hits.append(f"{path.relative_to(ROOT)}:{number}")
                break
    if hits:
        fail(f"疑似真实密钥：{', '.join(hits)}")
    else:
        ok("未发现疑似真实密钥（演示假密钥已标注）")


def check_real_emails() -> None:
    hits: list[str] = []
    for path in iter_source_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if REAL_EMAIL_PATTERN.search(text):
            hits.append(str(path.relative_to(ROOT)))
    if hits:
        fail(f"源码中出现真实邮箱域：{', '.join(hits)}")
    else:
        ok("源码未出现 gmail/qq/163/outlook 等真实邮箱域")


def check_dangerous_calls() -> None:
    hits: list[str] = []
    for path in (BACKEND / "app").rglob("*.py"):
        if any(part in SKIP_PARTS for part in path.parts):
            continue
        text = path.read_text(encoding="utf-8")
        if DANGEROUS_PATTERN.search(text):
            hits.append(str(path.relative_to(ROOT)))
    if hits:
        fail(f"后端出现 eval/exec：{', '.join(hits)}")
    else:
        ok("后端未使用 eval/exec 动态执行")


def check_python_licenses() -> None:
    requirement_files = [
        BACKEND / "requirements.txt",
        ROOT / "agent-service" / "requirements.txt",
        ROOT / "sdk" / "requirements.txt",
    ]
    unknown: list[str] = []
    for path in requirement_files:
        if not path.exists():
            fail(f"缺少依赖清单：{path.relative_to(ROOT)}")
            continue
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            name = re.split(r"[=<>!~]", line, maxsplit=1)[0].strip().lower()
            name = name.split("[")[0]
            license_name = PY_LICENSES.get(name)
            if license_name is None:
                unknown.append(name)
            elif license_name not in ALLOWED_LICENSES:
                fail(f"Python 依赖许可证不在允许清单：{name} ({license_name})")
    if unknown:
        warn(f"Python 依赖许可证待人工确认：{', '.join(unknown)}")
    else:
        ok("Python 直接依赖（平台/Agent/SDK）许可证均在允许清单内")


def check_node_licenses() -> None:
    path = FRONTEND / "package.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        fail("package.json 解析失败")
        return
    packages = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
    unknown: list[str] = []
    for name in packages:
        license_name = NODE_LICENSES.get(name)
        if license_name is None:
            unknown.append(name)
        elif license_name not in ALLOWED_LICENSES:
            fail(f"Node 依赖许可证不在允许清单：{name} ({license_name})")
    if unknown:
        warn(f"Node 依赖许可证待人工确认：{', '.join(unknown)}")
    else:
        ok("Node 直接依赖许可证均在允许清单内")


def check_synthetic_markers() -> None:
    seed = BACKEND / "app" / "seed.py"
    about = FRONTEND / "src" / "modules" / "blue" / "views" / "About.vue"
    problems = []
    if not seed.exists() or "合成" not in seed.read_text(encoding="utf-8"):
        problems.append("种子数据未标注合成")
    if not about.exists() or "合成数据" not in about.read_text(encoding="utf-8"):
        problems.append("前端合规页缺少合成数据声明")
    if problems:
        fail("；".join(problems))
    else:
        ok("种子数据与前端合规页均包含合成数据声明")


def check_license_text() -> None:
    text = (ROOT / "LICENSE").read_text(encoding="utf-8").lower()
    if "all rights reserved" not in text:
        fail("LICENSE 未声明 All Rights Reserved")
    else:
        ok("LICENSE 声明为闭源保留（All Rights Reserved）")


def main() -> int:
    print("=" * 60)
    print("智能体安全平台 Demo · 合规自检")
    print("=" * 60)
    check_required_files()
    check_gitignore()
    check_secrets()
    check_real_emails()
    check_dangerous_calls()
    check_python_licenses()
    check_node_licenses()
    check_synthetic_markers()
    check_license_text()

    print("-" * 60)
    print(f"结果：{len(failures)} 项失败，{len(warnings)} 项警告")
    if failures:
        print("请修复失败项后重跑。")
        return 1
    print("合规自检通过。提醒：本脚本为工程辅助，不替代法务与安全评审。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
