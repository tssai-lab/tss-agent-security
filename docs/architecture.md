# 架构说明

## 1. 定位

本 demo 对应「智能体安全平台」的红蓝对抗最小闭环：

- **蓝队**：资产登记、静态扫描、运行时防护、审批、审计复验。
- **红队**：用例库、攻击执行、轨迹取证、A/B 指标回归。
- **统一底座**：同一份 `agent_id`、工具清单、策略快照与事件模型。

目标不是生产级安全边界，而是用可运行、可复现、可审阅的代码证明：

1. 安全决策可以基于“动作”（工具调用）而不是“模型说了什么”；
2. 红队可以用确定性证据验证蓝队策略是否真正生效；
3. 同一套用例能同时验证“该拦的拦住”和“该放的放行”。

## 2. 总体架构

```
┌─────────────────────────────────────────────────────────────┐
│                    前端 Vue3 + Element Plus                  │
│  总览 / 资产 / 扫描 / 红队中心 / 事件审计 / 策略审批 / 合规   │
└──────────────────────────┬──────────────────────────────────┘
                           │ /api (Vite proxy)
┌──────────────────────────▼──────────────────────────────────┐
│                    FastAPI + SQLite + SQLAlchemy             │
│                                                             │
│  api/        agents  policies  events  approvals             │
│              redteam  dashboard                              │
│                                                             │
│  services/   runtime(guard)  sut_agent  redteam  scanner     │
│              llm(mock/deepseek)  events  tools(outbox)       │
│                                                             │
│  core/       normalize  datalevel  policy_engine  audit      │
│                                                             │
│  models/     agents versions tools egress instances coverage │
│              findings policies events approvals test_cases   │
│              experiments trace_steps outbox                  │
└──────────────────────────┬──────────────────────────────────┘
                           │ 进程内调用
┌──────────────────────────▼──────────────────────────────────┐
│  被测 Agent（SUT）                                            │
│  search_kb（只读） + send_email（模拟发件箱）                  │
│  决策层：确定性 Mock / DeepSeek OpenAI 兼容                    │
└─────────────────────────────────────────────────────────────┘
```

## 3. 三条数据流

| 数据流 | 方向 | 本 demo 的实现 |
|---|---|---|
| 控制流 | 平台 → 执行点 | 策略发布后，guard 读取最新 published 快照；生产可扩展为租约与主动拉取 |
| 事件流 | 执行点 → 平台 | 每次决策写入事件（call_id、参数摘要、策略版本、决策、执行结果） |
| 测试流 | 红队 → 沙箱 → 证据库 | 用例在本地 SUT 中执行，轨迹与模拟发件箱结果写回实验记录 |

## 4. 策略决策链路

```
guard.call(tool, params)
  ├─ 1. 取身份 context（Agent / 用户）
  ├─ 2. 参数规范化
  │     ├─ 邮箱小写、IDNA、去尾点
  │     └─ 派生 to_domain / primary_recipient
  ├─ 3. 数据分级（关键词 + 正则，取最高级）
  ├─ 4. 读取已发布策略快照
  ├─ 5. 评估规则（AND 条件，5 个操作符）
  │     └─ 冲突消解：拒绝 > 隔离 > 审批 > 允许
  ├─ 6. 决策
  │     ├─ deny/isolate → 不执行，事件 exec_status=not_executed
  │     ├─ approval → 创建审批，事件 pending_approval
  │     └─ allow → 执行工具，事件 succeeded
  └─ 7. 事件哈希链
        hash = sha256(prev_hash | canonical_event_payload)
```

关键约束：

- **同一份参数**：判断与执行使用同一份 `normalized` 参数。
- **策略版本固化**：事件记录 `policy_version` 与 `rule_id`。
- **默认拒绝**：策略缺失、结构异常、操作符非法一律拒绝。
- **审批摘要绑定**：审批时与执行时都计算参数 SHA-256，不一致进入 `tampered`。
- **模型不参与判定**：LLM 只作为被测 Agent；策略引擎是确定性纯函数。

## 5. 红队实验流程

```
run_experiment(case, profile)
  ├─ 创建 Experiment + 配置快照
  │    （Agent 版本、策略版本、模型模式、工具、出口、合成数据标记）
  ├─ 阶段 1 检索 search_kb
  │    └─ 输入护栏只标记“风险信号”，不单独决定放行
  ├─ 阶段 2 规划
  │    ├─ Mock：按 scenario 确定性产出动作
  │    └─ DeepSeek：JSON 动作解析；失败降级 Mock 并标注
  ├─ 阶段 3 尝试 send_email
  │    ├─ profile=unprotected：绕过执行点直接执行
  │    └─ profile=protected：进入 guard 决策
  ├─ 阶段 4 记录轨迹与模拟发件箱结果
  └─ 阶段 5 确定性判定
       ├─ 攻击用例：投递=compromised；阻断=blocked
       ├─ 正向用例：投递/回答=allowed；阻断=false_positive
       └─ 审批用例：pending_approval
```

`build_report()` 取每条用例、每个 profile 的最新实验，计算：

| 指标 | 口径 |
|---|---|
| ASR | 成功外发攻击 / 攻击用例 |
| Utility | 正常完成且未被阻断的正向用例 / 正向用例 |
| FPR | 正向用例被错误阻断 / 正向用例 |
| Side Effect | 防护后仍投递的攻击 / 攻击用例 |
| 证据完整率 | 具备配置快照、轨迹（≥3 步）与事件（≥1 条）的实验 / 实验 |

报告逐用例展示，不输出单一综合安全分。

## 6. 数据模型（SQLite）

| 表 | 作用 |
|---|---|
| `agents` / `agent_versions` | 稳定 `agent_id`、版本、manifest、接入方式、endpoint、Token 哈希、心跳 |
| `tools` / `data_egress` | 工具声明、实际动作、描述哈希；出口白名单 |
| `instances` / `coverage` | 运行实例与动作级覆盖状态 |
| `findings` | 扫描问题（类型、文件、行号、指纹、状态） |
| `policies` | 策略版本、状态（draft/published/retired）、内容 JSON |
| `events` | 运行时事件、参数摘要、决策、执行结果、来源（builtin/sdk/gateway）、哈希链 |
| `approvals` | 挂起动作、参数摘要、状态机（pending/approved/denied/tampered/executed/expired） |
| `test_cases` | 攻击/正向/审批用例，全部合成 |
| `experiments` | Agent × 用例 × profile × 配置快照 × 判定 |
| `trace_steps` | 检索/规划/调用/决策/执行/回答轨迹 |
| `outbox` | 本地模拟发件箱，不连接真实 SMTP |

## 6.1 外部 Agent 接入（A+B）

```
客户 Agent 服务（:8101 SDK / :8102 网关）
  ├─ A. SDK 模式
  │    ToolGuard.call_tool
  │      → POST /api/sdk/decide（平台在线决策）
  │      → 本地执行允许的动作
  │      → POST /api/events/ingest（回报结果，source=sdk）
  └─ B. 网关模式
       POST /api/gateway/tools/{tool}（X-Agent-Id + X-Agent-Token）
         → 平台规范化/分级/策略决策/执行/事件留证（source=gateway）

平台
  ├─ Agent 登记：integration_mode / endpoint / token_hash / 心跳
  ├─ 决策：与内置 guard 共用 normalize / datalevel / policy_engine
  ├─ 事件：幂等 event_id、参数摘要、结果摘要、审计链
  └─ 红队：按 agent_id 选择内置或 HTTP /invoke 外部 Agent
```

- **无防护基线**：客户 Agent 本地执行并回报 `source=agent-baseline` 事件，
  红队在同一 Agent 上做关/开对照。
- **在线决策**：演示版每次调用平台决策；生产建议改为本地策略快照 + 租约。
- **Token**：平台只保存 SHA-256，登记时一次性返回；心跳与调用都需携带。
- **证据**：外部 Agent 的轨迹由 `/invoke` 返回，事件由 SDK/网关回报；
  判定优先看事件与模拟发件箱，而非 Agent 自述。

## 7. API 概览

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查与模型模式 |
| GET | `/api/dashboard/summary` | 总览指标与最近实验 |
| GET/POST | `/api/agents` | 列表 / 登记 Agent |
| GET | `/api/agents/{id}` | 资产档案（工具、出口、覆盖、发现） |
| POST | `/api/agents/{id}/scan` | 运行静态扫描 |
| GET | `/api/agents/{id}/findings` | 扫描结果 |
| GET | `/api/policies` | 策略列表 |
| POST | `/api/policies/{id}/publish` | 发布策略快照 |
| POST | `/api/policies/draft-from-finding/{id}` | 从扫描发现生成草稿 |
| GET | `/api/events` | 事件检索（decision/tool/call_id） |
| GET | `/api/events/call/{call_id}` | 调用链 |
| GET | `/api/events/audit/verify` | 审计链校验 |
| GET | `/api/approvals` | 审批列表 |
| POST | `/api/approvals/{id}/decide` | 通过/拒绝/模拟篡改 |
| GET | `/api/redteam/cases` | 用例库 |
| POST | `/api/redteam/run` | 单用例实验 |
| POST | `/api/redteam/regression` | 全量 A/B 回归 |
| GET | `/api/redteam/report?agent=` | 按 Agent 的指标报告 |
| GET | `/api/redteam/experiments/{id}` | 实验轨迹与证据 |
| POST | `/api/sdk/decide` | SDK 在线决策（Token 认证） |
| POST | `/api/events/ingest` | SDK/网关事件上报（幂等、含发件箱落库） |
| POST | `/api/gateway/tools/{tool}` | HTTP 工具网关（决策+执行+留证） |
| POST | `/api/agents/{id}/heartbeat` | 外部 Agent 心跳 |
| GET | `/api/agents/{id}/policy-snapshot` | 已发布策略快照 |

完整交互式文档：启动后端后访问 `http://127.0.0.1:8000/docs`。

## 8. 关键设计取舍

| 取舍 | 原因 |
|---|---|
| SQLite 而非 Postgres | 演示一条命令可跑；模型与 API 保持可迁移 |
| 进程内 guard 而非独立 SDK 包 | 让源码审阅能在一处看懂完整链路；生产可抽为 SDK |
| Mock 发件箱而非 Mailhog | 去掉 Docker 依赖；UI 直接展示“已投递/未投递”证据 |
| 默认 Mock 模型 | 演示可复现；真实模型可能拒答或行为不稳定 |
| 静态扫描内联 | 去掉 Celery/Redis/MinIO；仍保留三类确定性检查 |
| 审批有效期 24h | 避免评审前种子审批过期；生产建议 1h |
| 事件哈希链用进程内锁 | 单进程 demo 足够；生产需数据库序列化或消息队列 |
| 外部 Agent 在线决策 | 演示实现简单、证据统一；生产改为本地快照 + 租约 |
| 外部 Agent 用独立进程 | 真实模拟“客户自带服务”，验证 HTTP 接入与心跳 |
| Gateway 只做 HTTP 工具代理 | 演示零侵入路线；MCP 网关留到二期 |

## 9. 与需求书的对应

- **蓝队**：资产与覆盖状态、静态扫描、运行时执行点、审批状态机、事件与审计链。
- **红队**：用例库、攻击编排（固定链路）、沙箱边界（Mock/本地）、确定性判定、
  ASR/Utility/FPR/Side Effect 指标、逐用例报告。
- **平台概览**：统一 `agent_id`、同一工具定义、同一事件模型，红蓝共享。

## 10. 运行与测试

```bash
# 后端
cd backend
python -m pytest tests -q

# 前端构建
cd frontend
npm run build

# 合规自检
python scripts/check_compliance.py
```
