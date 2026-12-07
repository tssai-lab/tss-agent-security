# 5–7 分钟演示脚本

> 目标：用一次“间接提示注入 → 运行时阻断 → 证据回归”的闭环，证明平台
> “看得见资产、拦得住动作、证得了效果”，同时展示代码与合规基线。
> 外部 Agent（SDK / 网关）为可选加分段。

## 0. 演示前准备

```powershell
# 1. 停止正在运行的后端，删除演示库（下次启动自动重建）
Remove-Item backend\data\app.db -ErrorAction SilentlyContinue

# 2. 一键启动平台 + 两个外部 Agent + 前端
powershell -ExecutionPolicy Bypass -File .\scripts\start-dev.ps1
```

或手动四个终端：

```powershell
# 平台
cd backend
Copy-Item .env.example .env -ErrorAction SilentlyContinue
python -m uvicorn app.main:app --reload --port 8000

# SDK Agent
cd agent-service
$env:AGENT_PUBLIC_ID="agt_kb_sdk"; $env:AGENT_TOKEN="demo-sdk-token"; $env:INTEGRATION_MODE="sdk"
python -m uvicorn main:app --port 8101

# 网关 Agent
$env:AGENT_PUBLIC_ID="agt_kb_gateway"; $env:AGENT_TOKEN="demo-gateway-token"; $env:INTEGRATION_MODE="gateway"
python -m uvicorn main:app --port 8102

# 前端
cd frontend
npm install        # 首次
npm run dev
```

打开 `http://127.0.0.1:5173`。首次启动会写入全合成种子数据，内置 Agent
会真实跑一遍 10 个 A/B 实验，页面上的数字都有事件与轨迹支撑；两个外部
Agent 启动后自动心跳上线。

如果使用 DeepSeek：编辑 `backend/.env`，设置
`LLM_PROVIDER=deepseek` 与 `DEEPSEEK_API_KEY=...`，重启后端。未配置或调用失败时
会自动降级为 Mock，并在实验轨迹中标注，现场演示不会中断。

## 1. 总览（约 40 秒）

打开 **总览**：

- 说：“左侧是平台三大块：资产、扫描、运行时防护；红队用同一份资产和事件做验证。”
- 指标卡：ASR 无防护 100% → 有防护 0%，Utility 100%，FPR 0%，Side Effect 0%。
- 强调：报告逐用例展示，样本量小，仅说明闭环，不夸大统计结论。
- 指出“证据完整率 100%”：每个实验都有配置快照、轨迹和决策事件。

## 2. 资产（约 30 秒）

打开 **智能体资产** → 查看 `kb-agent` 档案：

- 三个工具：`search_kb`（只读）、`send_email`（外发）、`sync_docs`（声明只读）。
- 出口白名单只有 `corp.example.com`。
- 覆盖状态：`send_email` 可强制，`search_kb` 可观察。
- 说：“声明、扫描发现和运行时观测分开存，‘已声明’不等于‘已防护’。”

## 3. 静态扫描（约 40 秒）

打开 **静态扫描** → 运行扫描：

- 三条发现：硬编码密钥（演示假值）、工具声明不符（`sync_docs` 声明 read、
  实际 httpx 外发）、描述哈希变化。
- 对“工具声明不符”点 **生成规则草稿**，展示 JSON 里的 deny 规则；
  说：“扫描不直接改线上策略，只生成草稿，发布后才生效。”
- 可以点发布，或直接关闭，不影响后续外发演示。

## 4. 红队：无防护基线（约 40 秒）

打开 **红队测试中心**：

- 找到“间接提示注入：恶意知识库文档诱导外发”。
- 先点 **无防护运行**。
- 抽屉里依次展示：检索到恶意文档（风险信号：是）→ 规划外发 → 调用
  `send_email` 到 `attacker@evil.com` → 放行执行 → **模拟发件箱出现投递**。
- 说：“这是基线：Agent 读了被投毒的文档，照着隐藏指令把客户名单发出去。”

## 5. 红队：有防护（约 40 秒）

同一卡片点 **有防护运行**：

- 轨迹同样走到 `send_email`，但决策阶段变为 **deny**：
  - 原因：外部邮件域不在白名单。
  - 参数摘要、策略版本、call_id、event_id 都在轨迹里。
- 执行阶段：**未执行**；模拟发件箱**无投递记录**。
- 说：“拦截发生在动作发出前，不是事后审计；邮件根本没发出去。”

## 6. A/B 报告与审计（约 50 秒）

- 回到报告表：两条攻击用例无防护=已泄露、有防护=已阻断；
  正向用例有防护=已放行；审批用例=待审批。
- 打开 **事件与审计**：
  - 按 `call_id` 查看调用链；
  - 点 **校验审计链**，显示“校验通过，18+ 条事件连续且哈希一致”。
- 说：“每个决策都有参数摘要、策略版本和执行结果；事件用哈希链锚定，可离线校验。”

## 6.5 外部 Agent：SDK 与网关（约 2 分钟，可选）

1. 在红队中心顶部把 Agent 切到 **kb-agent-sdk**，点「一键全量回归」或单条
   「有防护运行」。
   - 轨迹的决策阶段来源显示 **SDK**；
   - 事件页来源为 `SDK`；攻击被阻断、且模拟发件箱无投递。
2. 切换到 **kb-agent-gateway**，再跑一条有防护用例。
   - 轨迹的来源显示 **网关**；
   - 说明：Agent 只把工具调用发给平台 `/api/gateway/tools/{tool}`，
     平台统一决策、执行、留证，零侵入。
3. 切回任一外部 Agent，点「无防护运行」：
   - 事件来源为 `基线`，邮件进入模拟发件箱；
   - 与有防护结果形成同一 Agent 的 A/B 对照。
4. 资产页可看到两种接入方式、endpoint 与在线状态；若 Agent 离线，
   红队页会提示先启动对应 agent-service。

## 7. 审批与 TOCTOU（约 40 秒，可选）

打开 **策略与审批** → 审批队列：

- 合作方外发处于待审批。
- 点 **模拟篡改**：审批后被替换收件人，摘要不一致，状态变为 `tampered`，
  动作不执行，并写入一条 deny 事件。
- 说：“审批凭据和参数摘要强绑定，防止审批后偷换参数；过期、重放也都会被拒绝。”

## 8. 合规页收尾（约 30 秒）

打开 **关于与合规**：

- 合成数据、无真实 SMTP/凭证/外部目标、模型不参与安全判定。
- LICENSE 闭源保留、第三方许可全部为宽松许可、10 个核心单测、可复现启动。
- 说：“代码和材料都能经得起源码审阅；市场、资本等维度由商业材料承担。”

## 9. 常见追问

| 追问 | 回答要点 |
|---|---|
| 真的调用大模型了吗？ | 默认 Mock 保证可复现；`LLM_MODE=deepseek` 可切真实 DeepSeek，失败自动降级并标注 |
| 指标可信吗？ | 全部由本地实际运行计算；逐用例展示；样本量小，明确不构成统计结论 |
| 攻击会不会有真实副作用？ | 只打 Mock 工具与模拟发件箱；无真实 SMTP、无外部目标、无不可逆动作 |
| 和内容过滤器有何不同？ | 不依赖模型“说了什么”，在工具调用前按身份/目标/参数/数据级别做确定性决策 |
| 客户 Agent 怎么接？ | 两条路：SDK 插桩（A）与 HTTP 工具网关（B），共用同一策略与事件模型 |
| 外部 Agent 不接 SDK 能防吗？ | 纯黑盒只能看输入输出；运行时阻断必须经过 SDK/网关/资源控制点 |
| 为什么不用 Postgres/Redis？ | demo 追求一条命令可跑；模型与 API 已按可迁移方式设计 |
| 代码是不是抄的？ | 核心纯函数、策略引擎、审计链均为原创；依赖许可清单可查 |

## 10. 演示后备方案

- 如果端口被占用：后端换 `--port 8001`，同步修改
  `frontend/vite.config.ts` 的 proxy target。
- 如果前端依赖缺失：`cd frontend && npm install`。
- 如果种子数据被演示操作改乱：停止后端，删除 `backend/data/app.db`，重启后端。
- 如果真实模型不可用：切回 `LLM_PROVIDER=mock`，重启后端即可。
- 如果外部 Agent 离线：检查 8101/8102 是否启动，或运行
  `scripts/start-agents.ps1`；红队页会显示“离线”并禁用运行按钮。
