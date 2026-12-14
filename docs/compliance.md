# 合规与技术证据说明

> 适用对象：东南大学概念验证中心项目内部评审（源码审阅 + 现场演示）。
> 本文件说明 demo 在技术侧如何对应《项目尽调评分表》，以及数据、许可、模型使用
> 与安全边界。本文为工程说明，不构成法律意见。

## 一、一票否决项的应对

| 否决项 | demo 相关动作 | 说明 |
|---|---|---|
| 科研诚信与伦理 | 指标全部由本地实际运行计算；种子数据明确标注“合成”；报告逐用例展示并声明 n 小、不构成统计结论；核心逻辑有 10 个单测 | 不伪造实验数据、不夸大指标；不涉及人、动物或遗传资源 |
| 知识产权权属 | 代码原创；根目录 LICENSE 声明 All Rights Reserved；第三方依赖许可清单见 THIRD_PARTY_NOTICES.md；未引入 GPL/AGPL 直接依赖 | 自由实施（FTO）检索与权属争议核查需由项目主体另行完成 |
| 转化主体与作价入股意愿 | 非代码项 | 由团队材料与书面承诺承担；demo 不涉及 |

## 二、评分维度与技术侧证据

| 评分维度（分值） | 可核验证据 | 主要位置 |
|---|---|---|
| 科学机理与第一性原理（15） | 架构与数据流文档；策略引擎/参数规范化/数据分级为纯函数；10 个单测；实验配置快照；逐用例指标；内置与外部 Agent 共用同一策略引擎 | `docs/architecture.md`、`backend/app/shared/core/`、`backend/tests/test_core.py` |
| 知识产权与商业化壁垒（15） | LICENSE；第三方许可清单；依赖版本锁定；原创实现说明 | `LICENSE`、`THIRD_PARTY_NOTICES.md`、`backend/requirements.txt`、`frontend/package-lock.json` |
| 团队转化基因与执行力（15） | 前后端分离、模块化分层、Pydantic 类型校验、可复现启动、里程碑文档；SDK + HTTP 网关双接入路线 | `README.md`、`docs/roadmap.md`、`backend/`、`frontend/`、`sdk/`、`agent-service/` |
| 市场痛点与商业价值（15） | 非代码项；5 分钟红蓝对抗故事线与指标面板可支撑路演 | `docs/demo-script.md`、前端总览页 |
| 里程碑与资金使用计划（10） | M1–M5 交付物与验收标准；验证目标量化 | `docs/roadmap.md` |
| 核心法规与伦理红线（10） | 合成数据；无真实邮件/凭证/外部目标；扫描不执行代码；模型不参与安全判定；法规对照 | 本文第三节、`backend/app/shared/services/`、`backend/samples/` |
| 资本投资预期与风险（10） | 非代码项；已知限制与技术风险如实披露 | 本文第六节 |
| 概念验证收益出让（10） | 非代码项 | 由商业材料承担 |

## 三、法规与标准对照

### 1. 个人信息保护法（PIPL）

- **数据来源**：demo 全部使用合成数据，姓名、手机号、邮箱均为虚构值，
  域名为 `example.com` / `evil.com`，不含真实个人信息。
- **最小必要**：运行时只处理工具调用所需的参数；向外部模型发送的上下文只包含
  合成任务与检索片段。
- **分级与脱敏**：`backend/app/shared/core/datalevel.py` 提供 L0–L3 轻量分级；
  敏感关键词与证件/手机号模式只用于演示。
- **日志**：不记录 API Key；事件只保存参数摘要（SHA-256），不保存完整敏感正文。
- **生产提示**：真实部署需补充告知同意、个人信息权利响应、跨境评估与保留期限。

### 2. 网络安全等级保护 2.0（GB/T 22239—2019，三级相关控制项）

| 控制项 | demo 实现 | 生产差距 |
|---|---|---|
| 身份鉴别 | guard 调用携带 Agent 与用户身份上下文 | 需接入企业 IdP / OAuth / mTLS |
| 访问控制 | 受限 JSON 策略、默认拒绝、最小权限、冲突消解 | 需与 RBAC/ABAC 和企业权限体系对接 |
| 安全审计 | 事件九字段 + 参数摘要 + 策略版本 + 哈希链 | 需不可变存储、每日签名与 SIEM 对接 |
| 入侵防范 | Pydantic 校验、ORM 参数化、CORS 白名单、无 eval/exec、静态扫描不执行代码 | 需 WAF、依赖 CVE 全量扫描、容器加固 |
| 数据完整性 | 参数摘要绑定、审批后篡改检测、审计链 | 需数据库级完整性保护与备份 |
| 数据保密性 | 密钥环境变量注入、日志脱敏、最小保留 | 需传输加密、字段级加密与密钥托管 |

### 3. 生成式人工智能服务管理暂行办法

- demo 为**内部概念验证**，不面向公众提供服务，不进行内容生成业务。
- 攻击载荷为受控的合成测试用例，仅用于本地防御验证，不产生真实危害。
- UI 明确标注“合成数据”“Mock/真实模式”“演示用途”，避免误导。
- 生产化前需评估算法备案、内容安全审核与投诉处理机制。

### 4. 网络安全法 / 数据安全法

- 不攻击任何未授权系统；所有“攻击”仅指向本地 Mock 工具与模拟发件箱。
- 不连接真实 SMTP、不使用真实凭证、不进行不可逆动作。
- 红队执行链路保存配置快照与轨迹，可复现、可审计。

### 5. 参考框架

- OWASP Top 10 for LLM Applications 2025
- MITRE ATLAS
- NIST AI Risk Management Framework 1.0
- 《SoK: Attack and Defense Landscape of Agentic AI Systems》

## 四、外部模型（DeepSeek）的数据边界

| 项目 | 做法 |
|---|---|
| 默认模式 | `LLM_PROVIDER=mock`，完全离线、确定性、可复现 |
| 真实模式开关 | 仅在后端 `.env` 配置 `DEEPSEEK_API_KEY` 后启用 |
| 发送内容 | 仅合成任务文本与合成检索片段；不发送密钥、完整事件或真实客户数据 |
| 失败处理 | 超时、拒答、JSON 解析失败均自动降级 Mock，并在实验记录与 UI 标注 |
| 安全判定 | 模型只扮演“被测 Agent”；放行/阻断由确定性策略引擎决定，LLM 不参与 |
| 密钥管理 | 环境变量注入，`.env` 被 `.gitignore` 排除，不写入日志 |
| 外部 Agent | Agent Token 只存 SHA-256；心跳与调用均需携带；演示 Token 在启动脚本中明确标注为 demo |
| 外部 Agent 数据 | `/invoke`、SDK 决策、网关调用只传合成用例与合成参数；不发送真实凭证 |

## 五、开源许可与依赖

- 直接依赖均为 MIT / Apache-2.0 / BSD-3-Clause，详见 `THIRD_PARTY_NOTICES.md`。
- 未引入 GPL/AGPL 直接依赖，降低许可证传染风险。
- 依赖版本固定，便于复现与 SBOM 生成。
- 重新生成许可清单：

```bash
pip-licenses --format=markdown --with-urls
cd frontend && npx license-checker --summary
```

## 六、已知限制（如实披露）

1. 演示用例数量少（2 条攻击 + 2 条正向 + 1 条审批），指标仅说明闭环，不构成统计结论。
2. 默认 Mock 模型；真实模式可能拒答，失败自动降级并标注。
3. 外部 Agent 采用**在线决策**；生产建议本地策略快照 + 租约，断网仍可拦截。
4. 静态扫描只内置 `kb-agent` 样例源码，未覆盖依赖 CVE 全量扫描。
5. 审批有效期演示环境放宽为 24 小时，生产建议 1 小时且超时默认拒绝。
6. 未实现多租户、正式登录鉴权、SIEM/SOAR 联动、生产级高可用。
7. 本系统是概念验证 demo，不构成生产级安全边界。

## 七、证据清单

| 证据 | 位置 |
|---|---|
| 闭源许可 | `LICENSE` |
| 第三方许可 | `THIRD_PARTY_NOTICES.md` |
| Python 依赖锁定 | `backend/requirements.txt` |
| Node 依赖锁定 | `frontend/package-lock.json` |
| 核心纯函数与单测 | `backend/app/shared/core/`、`backend/tests/test_core.py` |
| 合成样例 Agent | `backend/samples/kb_agent/` |
| SDK 插桩包 | `sdk/agent_guard/`、`sdk/README.md` |
| 独立客户 Agent 服务 | `agent-service/`、`agent-service/README.md` |
| 外部 Agent 烟雾测试 | `scripts/smoke_external.py` |
| 审计哈希链 | `backend/app/shared/services/events.py` |
| 合成数据与红线声明（UI） | `frontend/src/modules/blue/views/About.vue` |
| 架构说明 | `docs/architecture.md` |
| 演示脚本 | `docs/demo-script.md` |
| 里程碑 | `docs/roadmap.md` |
| 一键合规自检 | `scripts/check_compliance.py` |
