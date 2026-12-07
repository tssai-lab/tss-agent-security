# 客户 Agent 服务（演示）

一个独立的 HTTP 服务，模拟“客户自带的、具备工具调用能力的 Agent”。
平台通过 `POST /invoke` 下发攻击/正向用例，它返回最终回答与完整轨迹。

## 依赖

与平台后端使用同一 Python 环境即可；也可单独安装：

```bash
python -m pip install -r requirements.txt
```

## 启动

```powershell
# SDK 接入
$env:AGENT_PUBLIC_ID="agt_kb_sdk"
$env:AGENT_TOKEN="demo-sdk-token"
$env:INTEGRATION_MODE="sdk"
python -m uvicorn main:app --port 8101

# HTTP 工具网关接入
$env:AGENT_PUBLIC_ID="agt_kb_gateway"
$env:AGENT_TOKEN="demo-gateway-token"
$env:INTEGRATION_MODE="gateway"
python -m uvicorn main:app --port 8102
```

平台需先运行在 `http://127.0.0.1:8000`。启动后会自动向平台心跳，
前端资产页显示“在线”。

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 服务状态、Agent ID、接入方式 |
| POST | `/invoke` | 接收 `experiment_id / profile / llm_mode / case`，返回回答与轨迹 |

`/invoke` 返回包含：`trace`（检索→规划→工具调用→决策→执行）、
`delivered / blocked / approval_pending`、`llm_mode_used`。

## 两种接入方式

- `INTEGRATION_MODE=sdk`：工具调用前走 `sdk/agent_guard`，平台在线决策；
  SDK 执行工具并回报事件。
- `INTEGRATION_MODE=gateway`：工具调用发给平台 `/api/gateway/tools/{tool}`，
  平台统一决策、执行、留证。
- 两种模式都支持 `profile=unprotected`：本地执行并回报基线事件，供红队 A/B。

## 模型

- 默认 Mock，确定性复现提示注入行为。
- 可配置 DeepSeek（OpenAI 兼容）：`LLM_PROVIDER=deepseek` + `DEEPSEEK_API_KEY`。
- 真实模型失败、拒答或 JSON 解析失败时自动降级 Mock，并在轨迹中标明。

## 边界

- 邮件只写平台模拟发件箱，不连接真实 SMTP。
- 所有客户名单、邮箱、文档均为合成数据。
- 本服务是概念验证 demo，不是生产级 Agent 运行时。
