<template>
  <div class="page">
    <div class="page-header">
      <div>
        <div class="page-title">关于与合规</div>
        <div class="page-sub">
          本页只列技术侧可核验的证据。市场、团队履历、资本与收益出让等维度由
          商业材料承担；这里说明 demo 本身如何经得起源码与合规审阅。
        </div>
      </div>
      <el-tag :type="health?.real_llm_enabled ? 'success' : 'info'" effect="dark" round>
        {{
          health?.real_llm_enabled
            ? 'DeepSeek 真实模式已启用'
            : 'Mock 模式（默认，可复现）'
        }}
      </el-tag>
    </div>

    <el-row :gutter="16">
      <el-col :md="12" style="margin-bottom: 16px">
        <el-card class="card card-pad" shadow="never" style="height: 100%">
          <div class="section-title"><span class="bar"></span>数据与伦理声明</div>
          <ul class="about-list">
            <li>全部客户、邮箱、文档与攻击载荷均为<strong>合成数据</strong>，域名为 example.com / evil.com。</li>
            <li>邮件只写入<strong>本地模拟发件箱</strong>，不连接真实 SMTP，不向任何第三方发送。</li>
            <li>不使用真实凭证、不访问外部目标、不执行不可逆动作；扫描器只做静态分析，不执行被扫代码。</li>
            <li>真实模型模式仅发送合成上下文；密钥通过环境变量注入，不落代码、不落日志。</li>
            <li>安全策略由确定性引擎决策，LLM 不参与放行判定，也不作为唯一安全结论。</li>
          </ul>
        </el-card>
      </el-col>
      <el-col :md="12" style="margin-bottom: 16px">
        <el-card class="card card-pad" shadow="never" style="height: 100%">
          <div class="section-title"><span class="bar"></span>许可与权属</div>
          <ul class="about-list">
            <li>本项目为<strong>闭源专有成果</strong>，根目录 LICENSE 声明 All Rights Reserved。</li>
            <li>第三方依赖均为 MIT / Apache-2.0 / BSD 等宽松许可，清单见仓库 THIRD_PARTY_NOTICES.md。</li>
            <li>代码原创，策略引擎、参数规范化、审计链等核心逻辑未引入 GPL/AGPL 代码。</li>
            <li>正式申报前，版权人名称与权属安排应由项目主体与相关机构确认。</li>
          </ul>
        </el-card>
      </el-col>
    </el-row>

    <el-card class="card card-pad" shadow="never" style="margin-bottom: 16px">
      <div class="section-title"><span class="bar"></span>外部 Agent 接入（A + B）</div>
      <el-row :gutter="16">
        <el-col :md="12">
          <div class="about-subtitle">A. SDK 插桩（kb-agent-sdk · :8101）</div>
          <ul class="about-list">
            <li>客户 Agent 在每次工具调用前调用 `ToolGuard.call_tool`。</li>
            <li>平台 `/api/sdk/decide` 在线决策，SDK 用同一份规范化参数执行。</li>
            <li>执行结果通过 `/api/events/ingest` 回报，来源标记为 SDK。</li>
          </ul>
        </el-col>
        <el-col :md="12">
          <div class="about-subtitle">B. HTTP 工具网关（kb-agent-gateway · :8102）</div>
          <ul class="about-list">
            <li>客户 Agent 把工具调用发给平台 `/api/gateway/tools/{tool}`。</li>
            <li>平台统一完成决策、执行与留证，零侵入接入。</li>
            <li>来源标记为网关；与 SDK 共用同一套策略与事件模型。</li>
          </ul>
        </el-col>
      </el-row>
      <div class="muted" style="font-size: 12px; line-height: 1.8; margin-top: 10px">
        两种方式都支持“无防护基线”对照：Agent 本地执行并回报基线事件，红队在同一 Agent 上做 A/B。
        平台只保存 Agent Token 的 SHA-256，不落明文。
      </div>
    </el-card>

    <el-card class="card card-pad" shadow="never" style="margin-bottom: 16px">
      <div class="section-title"><span class="bar"></span>与尽调评分维度的技术侧对照</div>
      <el-table :data="scoringRows" size="small">
        <el-table-column prop="dimension" label="评分维度" width="210" />
        <el-table-column prop="score" label="分值" width="70" />
        <el-table-column prop="evidence" label="本 demo 可核验的证据" min-width="360" />
      </el-table>
      <div class="muted" style="font-size: 12px; margin-top: 10px">
        技术侧证据不能替代商业材料；本表用于帮助评审快速定位代码与文档。
      </div>
    </el-card>

    <el-row :gutter="16">
      <el-col :md="12" style="margin-bottom: 16px">
        <el-card class="card card-pad" shadow="never" style="height: 100%">
          <div class="section-title"><span class="bar"></span>工程合规基线</div>
          <ul class="about-list">
            <li>密钥零入库：.env.example + pydantic-settings + .gitignore + 日志脱敏。</li>
            <li>输入校验：Pydantic 强类型；数据库访问走 SQLAlchemy 参数化。</li>
            <li>红队边界：Mock 工具与模拟发件箱，禁止真实高权限凭证进入沙箱。</li>
            <li>可复现：锁定依赖版本、合成种子数据、实验配置快照、10 个核心单测。</li>
            <li>可追溯：事件九字段 + 参数摘要 + 策略版本 + 哈希审计链 + 证据导出接口。</li>
            <li>透明披露：UI 标注 Mock/真实模式、样本量与“演示用途”，不夸大指标。</li>
          </ul>
        </el-card>
      </el-col>
      <el-col :md="12" style="margin-bottom: 16px">
        <el-card class="card card-pad" shadow="never" style="height: 100%">
          <div class="section-title"><span class="bar"></span>已知限制（如实披露）</div>
          <ul class="about-list">
            <li>演示用例数量少（n 小），指标仅说明闭环，不构成统计结论。</li>
            <li>默认 Mock 模型；DeepSeek 真实模式下模型可能拒答，失败自动降级并标注。</li>
            <li>静态扫描只内置 kb-agent 样例源码，未覆盖依赖 CVE 全量扫描。</li>
            <li>外部 Agent 采用在线决策；生产建议改为本地策略快照 + 租约，断网仍可拦截。</li>
            <li>审批有效期放宽为 24 小时；生产建议 1 小时且超时默认拒绝。</li>
            <li>未实现多租户、SIEM/SOAR 联动、正式身份认证与生产级高可用。</li>
            <li>本系统是概念验证 demo，不构成生产级安全边界。</li>
          </ul>
        </el-card>
      </el-col>
    </el-row>

    <el-card class="card card-pad" shadow="never" style="margin-bottom: 16px">
      <div class="section-title"><span class="bar"></span>法规与标准参考</div>
      <div class="tag-gap">
        <el-tag
          v-for="item in regulations"
          :key="item"
          type="info"
          effect="plain"
        >
          {{ item }}
        </el-tag>
      </div>
      <div class="muted" style="font-size: 12px; line-height: 1.8; margin-top: 12px">
        个保法：合成数据、最小化与脱敏；等保 2.0：身份、审计、最小权限与出站控制；
        生成式 AI 办法：内容安全提示与沙箱边界。以上为工程实践说明，不构成法律意见。
      </div>
    </el-card>

    <el-card class="card card-pad" shadow="never">
      <div class="section-title"><span class="bar"></span>主要第三方组件</div>
      <el-table :data="dependencies" size="small">
        <el-table-column prop="name" label="组件" width="220" />
        <el-table-column prop="license" label="许可" width="150" />
        <el-table-column prop="role" label="用途" min-width="260" />
      </el-table>
      <div class="muted" style="font-size: 12px; margin-top: 10px">
        完整清单与版本见仓库 THIRD_PARTY_NOTICES.md 与 backend/requirements.txt、
        frontend/package-lock.json。
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api } from '../../../shared/api/client'
import type { Health } from '../../../shared/api/types'

const health = ref<Health | null>(null)

const scoringRows = [
  {
    dimension: '科学机理与第一性原理',
    score: '15',
    evidence:
      '架构与数据流文档；确定性策略引擎、参数规范化、数据分级均为纯函数并配单测；实验保存配置快照，指标逐用例计算。',
  },
  {
    dimension: '知识产权与商业化壁垒',
    score: '15',
    evidence:
      '原创代码；LICENSE 版权声明；第三方许可清单与 SBOM；依赖全部为宽松许可，可后续申请软著。',
  },
  {
    dimension: '团队转化基因与执行力',
    score: '15',
    evidence:
      '前后端分离、模块化分层、Pydantic 类型校验、10 个核心单测、可复现启动与里程碑文档。',
  },
  {
    dimension: '市场痛点与商业价值',
    score: '15',
    evidence: '非代码项；5 分钟红蓝对抗故事线与指标面板可作为路演支撑，由商业材料承担。',
  },
  {
    dimension: '里程碑与资金使用计划',
    score: '10',
    evidence: 'docs/roadmap.md 把 M1–M5 与交付物、验收标准对应，验证目标可量化。',
  },
  {
    dimension: '核心法规与伦理红线',
    score: '10',
    evidence:
      '合成数据、无真实邮件/凭证/外部目标、扫描不执行代码、模型不参与安全判定；附个保法/等保/生成式 AI 对照说明。',
  },
  {
    dimension: '资本投资预期与风险',
    score: '10',
    evidence: '非代码项；已知限制与 Mock 边界如实披露，技术风险可评估。',
  },
  {
    dimension: '概念验证收益出让',
    score: '10',
    evidence: '非代码项；由商业材料承担。',
  },
]

const regulations = [
  '个人信息保护法（PIPL）',
  '数据安全法',
  '网络安全法',
  'GB/T 22239—2019 等保 2.0 三级相关控制项',
  '生成式人工智能服务管理暂行办法',
  'OWASP Top 10 for LLM Applications 2025',
  'MITRE ATLAS',
  'NIST AI RMF 1.0',
]

const dependencies = [
  { name: 'FastAPI', license: 'MIT', role: '后端 Web 框架与 OpenAPI 文档' },
  { name: 'SQLAlchemy', license: 'MIT', role: 'ORM 与参数化数据库访问' },
  { name: 'Pydantic / pydantic-settings', license: 'MIT', role: '请求校验与环境配置' },
  { name: 'PyYAML', license: 'MIT', role: '解析 agent.yaml 清单' },
  { name: 'OpenAI Python SDK', license: 'Apache-2.0', role: 'DeepSeek OpenAI 兼容调用' },
  { name: 'Vue 3', license: 'MIT', role: '前端框架' },
  { name: 'Element Plus', license: 'MIT', role: '前端组件库' },
  { name: 'ECharts', license: 'Apache-2.0', role: '指标图表' },
  { name: 'Vite', license: 'MIT', role: '前端构建工具' },
]

onMounted(async () => {
  try {
    health.value = await api.health()
  } catch {
    health.value = null
  }
})
</script>

<style scoped>
.about-list {
  margin: 0;
  padding-left: 18px;
  color: #475569;
  font-size: 13px;
  line-height: 1.9;
}

.about-list li {
  margin-bottom: 4px;
}

.about-subtitle {
  font-size: 13px;
  font-weight: 700;
  color: #17395c;
  margin-bottom: 6px;
}
</style>
