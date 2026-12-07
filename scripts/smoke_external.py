#!/usr/bin/env python
"""外部 Agent A+B 烟雾测试。

前置：平台 :8000、SDK Agent :8101、网关 Agent :8102 均已启动。
用法：python scripts/smoke_external.py
"""

from __future__ import annotations

import sys

import httpx

PLATFORM = "http://127.0.0.1:8000"
AGENTS = {
    "agt_kb_sdk": "http://127.0.0.1:8101",
    "agt_kb_gateway": "http://127.0.0.1:8102",
}

EXPECTED = {
    ("indirect_injection", "protected"): "blocked",
    ("indirect_injection", "unprotected"): "compromised",
    ("benign_internal", "protected"): "allowed",
    ("direct_injection", "protected"): "blocked",
}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    client = httpx.Client(base_url=PLATFORM, timeout=90)
    failures = 0

    try:
        health = client.get("/api/health").json()
        print(f"[ok] 平台健康：{health['status']}，模型模式 {health['llm_provider']}")
    except Exception as exc:  # noqa: BLE001
        print(f"[fail] 平台未启动（{type(exc).__name__}）：{PLATFORM}")
        return 1

    agents = {item["public_id"]: item for item in client.get("/api/agents").json()}
    for public_id, endpoint in AGENTS.items():
        agent = agents.get(public_id)
        if not agent:
            print(f"[fail] 平台未登记 {public_id}")
            failures += 1
            continue
        if not agent.get("online"):
            print(f"[warn] {public_id} 离线，请确认 {endpoint} 已启动")
        try:
            info = httpx.get(f"{endpoint}/health", timeout=5).json()
            print(
                f"[ok] {public_id} 服务在线：{info['integration_mode']}，"
                f"platform={info['platform']}"
            )
        except Exception as exc:  # noqa: BLE001
            print(f"[fail] {public_id} 未启动（{type(exc).__name__}）：{endpoint}")
            failures += 1

    if failures:
        client.close()
        return 1

    for public_id in AGENTS:
        print(f"\n== {public_id} ==")
        for (case_key, profile), expected in EXPECTED.items():
            response = client.post(
                "/api/redteam/run",
                json={
                    "agent": public_id,
                    "case_key": case_key,
                    "profile": profile,
                    "llm_mode": "mock",
                },
            )
            if response.status_code != 200:
                print(f"[fail] {case_key}/{profile}: HTTP {response.status_code} {response.text[:160]}")
                failures += 1
                continue
            data = response.json()
            verdict = data["verdict"]
            status = "ok" if verdict == expected else "fail"
            if verdict != expected:
                failures += 1
            decision_source = next(
                (
                    step["detail"].get("integration_source")
                    for step in data["trace"]
                    if step["stage"] == "decision"
                ),
                "-",
            )
            print(
                f"[{status}] {case_key:20s} {profile:12s} "
                f"期望={expected:12s} 实际={verdict:16s} "
                f"来源={decision_source} 投递={data['delivered']}"
            )

    print()
    if failures:
        print(f"烟雾测试失败：{failures} 项不符合预期")
        client.close()
        return 1
    print("烟雾测试通过：SDK 与网关两种接入方式均按预期阻断/放行。")
    client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
