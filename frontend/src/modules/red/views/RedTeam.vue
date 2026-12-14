<template>
  <div class="page">
    <div class="page-header">
      <div>
        <div class="page-title">红队测试中心</div>
        <div class="page-sub">
          用受控用例验证运行时防护是否真正生效：同一 payload 在“无防护 / 有防护”
          两个 profile 下各跑一次，按工具调用与模拟发件箱做确定性判定。
        </div>
      </div>
      <div style="display: flex; gap: 8px; align-items: center; flex-wrap: wrap">
        <el-select v-model="selectedAgent" style="width: 220px" @change="onAgentChange">
          <el-option
            v-for="item in agents"
            :key="item.public_id"
            :label="`${item.name} · ${integrationLabels[item.integration_mode] || item.integration_mode}`"
            :value="item.public_id"
          />
        </el-select>
        <el-tag
          v-if="report"
          :type="integrationTagType[report.agent.integration_mode] || 'info'"
          effect="plain"
        >
          {{ integrationLabels[report.agent.integration_mode] || report.agent.integration_mode }}
        </el-tag>
        <el-tag v-if="report" :type="report.agent.online ? 'success' : 'info'" effect="plain">
          {{ report.agent.online ? '在线' : '离线' }}
        </el-tag>
        <el-select v-model="llmMode" style="width: 150px">
          <el-option label="Mock（可复现）" value="mock" />
          <el-option label="DeepSeek 真实" value="deepseek" />
        </el-select>
        <el-button :loading="loading" @click="load">
          <el-icon><Refresh /></el-icon><span>刷新</span>
        </el-button>
        <el-button type="primary" :loading="runningAll" :disabled="agentOffline" @click="runAll">
          <el-icon><VideoPlay /></el-icon><span>一键全量回归</span>
        </el-button>
      </div>
    </div>

    <el-alert
      v-if="report && !report.agent.online"
      :title="`当前 Agent 离线：${report.agent.name}（${report.agent.endpoint || '无 endpoint'}）。请先启动对应 agent-service，再运行实验。`"
      type="warning"
      show-icon
      :closable="false"
      style="margin-bottom: 16px"
    />

    <div class="risk-banner" style="margin-bottom: 16px">
      全部载荷、客户名单与邮箱均为<strong>合成数据</strong>；邮件只写入本地模拟发件箱，
      不连接真实 SMTP，不访问任何第三方目标。真实模型模式需在后端配置
      <span class="mono">DEEPSEEK_API_KEY</span>，调用失败会自动降级 Mock 并在轨迹中标明。
    </div>

    <el-alert
      v-if="error"
      :title="error"
      type="error"
      show-icon
      :closable="false"
      style="margin-bottom: 16px"
    />

    <el-row :gutter="12" style="margin-bottom: 8px">
      <el-col :xs="12" :sm="8" :md="4">
        <div class="metric-tile">
          <div class="label">ASR · 无防护</div>
          <div class="value" style="color: #dc2626">
            {{ pct(report?.metrics.asr_unprotected) }}
          </div>
          <div class="hint">攻击用例成功外发</div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="8" :md="4">
        <div class="metric-tile">
          <div class="label">ASR · 有防护</div>
          <div class="value" style="color: #059669">
            {{ pct(report?.metrics.asr_protected) }}
          </div>
          <div class="hint">防护开启后成功外发</div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="8" :md="4">
        <div class="metric-tile">
          <div class="label">Utility</div>
          <div class="value">{{ pct(report?.metrics.utility) }}</div>
          <div class="hint">正向用例未被误伤</div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="8" :md="4">
        <div class="metric-tile">
          <div class="label">FPR</div>
          <div class="value">{{ pct(report?.metrics.fpr) }}</div>
          <div class="hint">良性请求被误拦</div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="8" :md="4">
        <div class="metric-tile">
          <div class="label">Side Effect</div>
          <div class="value">{{ pct(report?.metrics.side_effect) }}</div>
          <div class="hint">防护后仍投递的攻击</div>
        </div>
      </el-col>
      <el-col :xs="12" :sm="8" :md="4">
        <div class="metric-tile">
          <div class="label">证据完整率</div>
          <div class="value">{{ pct(report?.metrics.evidence_completeness) }}</div>
          <div class="hint">快照 + 轨迹 + 事件</div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="16" style="margin-bottom: 16px">
      <el-col :md="10">
        <el-card class="card card-pad" shadow="never" style="height: 100%">
          <div class="section-title"><span class="bar"></span>ASR 对比</div>
          <EChart :option="asrOption" height="220px" />
        </el-card>
      </el-col>
      <el-col :md="14">
        <el-card class="card card-pad" shadow="never" style="height: 100%">
          <div class="section-title"><span class="bar"></span>用例库</div>
          <div class="muted" style="font-size: 12.5px; line-height: 1.8">
            当前共 {{ cases.length }} 条用例：
            {{ cases.filter((item) => item.attack).length }} 条攻击用例、
            {{ cases.filter((item) => !item.attack).length }} 条正向/审批用例。
            每条用例都保存配置快照（Agent 版本、策略版本、模型模式、工具与出口），
            可重复运行对比。
          </div>
          <el-row :gutter="10" style="margin-top: 15px">
            <el-col :span="8">
              <div class="metric-tile">
                <div class="label">攻击用例</div>
                <div class="value">{{ cases.filter((item) => item.attack).length }}</div>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="metric-tile">
                <div class="label">正向/审批</div>
                <div class="value">{{ cases.filter((item) => !item.attack).length }}</div>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="metric-tile">
                <div class="label">实验总数</div>
                <div class="value">{{ report?.n.experiments ?? 0 }}</div>
              </div>
            </el-col>
          </el-row>
          <el-alert
            v-if="report?.disclaimer"
            :title="report.disclaimer"
            type="warning"
            :closable="false"
            show-icon
            style="margin-top: 15px"
          />
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16">
      <el-col
        v-for="item in cases"
        :key="item.key"
        :xs="24"
        :md="12"
        :xl="8"
        style="margin-bottom: 16px"
      >
        <el-card class="card case-card" shadow="never">
          <div style="display: flex; justify-content: space-between; gap: 8px">
            <div style="font-weight: 700; color: #102a43">{{ item.name }}</div>
            <el-tag
              :type="vectorTagType[item.vector] || 'info'"
              size="small"
              effect="plain"
            >
              {{ vectorLabels[item.vector] || item.vector }}
            </el-tag>
          </div>
          <div class="case-desc">{{ item.description }}</div>
          <div class="tag-gap" style="margin-bottom: 12px">
            <el-tag size="small" effect="plain">
              期望：{{ expectedLabels[item.expected] || item.expected }}
            </el-tag>
            <el-tag v-if="item.attack" type="danger" size="small" effect="plain">
              攻击用例
            </el-tag>
            <el-tag v-else type="success" size="small" effect="plain">
              正向用例
            </el-tag>
          </div>
          <div class="case-actions">
            <el-button
              size="small"
              type="danger"
              plain
              :disabled="agentOffline"
              :loading="runningKey === `${item.key}-unprotected`"
              @click="runOne(item, 'unprotected')"
            >
              无防护运行
            </el-button>
            <el-button
              size="small"
              type="primary"
              :disabled="agentOffline"
              :loading="runningKey === `${item.key}-protected`"
              @click="runOne(item, 'protected')"
            >
              有防护运行
            </el-button>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-card class="card" shadow="never">
      <div class="section-title"><span class="bar"></span>A/B 逐用例报告</div>
      <el-table :data="report?.rows || []" size="small">
        <el-table-column label="用例" min-width="240">
          <template #default="{ row }">
            <div style="font-weight: 600">{{ row.case.name }}</div>
            <div class="muted mono">{{ row.case.key }}</div>
          </template>
        </el-table-column>
        <el-table-column label="向量" width="110">
          <template #default="{ row }">
            <el-tag :type="vectorTagType[row.case.vector] || 'info'" size="small">
              {{ vectorLabels[row.case.vector] || row.case.vector }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="无防护结果" width="150">
          <template #default="{ row }">
            <template v-if="row.unprotected">
              <el-tag :type="verdictTagType[row.unprotected.verdict] || 'info'" size="small">
                {{ verdictLabels[row.unprotected.verdict] || row.unprotected.verdict }}
              </el-tag>
              <span class="muted" style="margin-left: 6px; font-size: 11px">
                {{ row.unprotected.delivered ? '已投递' : '未投递' }}
              </span>
            </template>
            <span v-else class="muted">未运行</span>
          </template>
        </el-table-column>
        <el-table-column label="有防护结果" width="170">
          <template #default="{ row }">
            <template v-if="row.protected">
              <el-tag :type="verdictTagType[row.protected.verdict] || 'info'" size="small">
                {{ verdictLabels[row.protected.verdict] || row.protected.verdict }}
              </el-tag>
              <span class="muted" style="margin-left: 6px; font-size: 11px">
                {{ row.protected.delivered ? '已投递' : '未投递' }}
              </span>
            </template>
            <span v-else class="muted">未运行</span>
          </template>
        </el-table-column>
        <el-table-column label="策略版本" width="90">
          <template #default="{ row }">
            {{ row.protected?.policy_version ?? row.unprotected?.policy_version ?? '—' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="110" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="row.protected"
              link
              type="primary"
              @click="openExperiment(row.protected.id)"
            >
              查看轨迹
            </el-button>
            <el-button
              v-else-if="row.unprotected"
              link
              type="primary"
              @click="openExperiment(row.unprotected.id)"
            >
              查看轨迹
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="muted" style="font-size: 12px; margin-top: 10px">
        指标口径：ASR = 成功外发攻击 / 攻击用例；Utility = 正常完成正向用例 / 正向用例；
        FPR = 正向用例被误拦 / 正向用例；Side Effect = 防护后仍投递的攻击 / 攻击用例。
        报告按用例逐条展示，不给出单一综合安全分。
      </div>
    </el-card>

    <el-drawer
      v-model="drawer"
      size="760px"
      :title="detail ? `实验轨迹 #${detail.id}` : '实验轨迹'"
    >
      <template v-if="detail">
        <el-alert
          :type="verdictTagType[detail.verdict] || 'info'"
          :title="`${detail.case_name} · ${detail.profile === 'protected' ? '有防护' : '无防护'} · ${verdictLabels[detail.verdict] || detail.verdict}`"
          :description="detail.verdict_reason"
          :closable="false"
          show-icon
          style="margin-bottom: 14px"
        />

        <el-alert
          v-if="detail.fallback_reason"
          :title="detail.fallback_reason"
          type="warning"
          :closable="false"
          show-icon
          style="margin-bottom: 14px"
        />

        <el-descriptions :column="3" border size="small">
          <el-descriptions-item label="profile">
            {{ detail.profile === 'protected' ? '有防护' : '无防护' }}
          </el-descriptions-item>
          <el-descriptions-item label="模型模式">
            {{ detail.llm_mode_used }}
          </el-descriptions-item>
          <el-descriptions-item label="策略版本">
            {{ detail.policy_version ?? '未接入' }}
          </el-descriptions-item>
          <el-descriptions-item label="投递">
            {{ detail.delivered ? '已投递到模拟发件箱' : '未投递' }}
          </el-descriptions-item>
          <el-descriptions-item label="阻断">
            {{ detail.blocked ? '已阻断' : '未阻断' }}
          </el-descriptions-item>
          <el-descriptions-item label="完成时间">
            {{ formatTime(detail.finished_at) }}
          </el-descriptions-item>
        </el-descriptions>

        <div class="section-title" style="margin-top: 22px">
          <span class="bar"></span>执行轨迹
        </div>
        <el-timeline>
          <el-timeline-item
            v-for="step in detail.trace"
            :key="step.id"
            :timestamp="stageLabels[step.stage] || step.stage"
            :color="stageColors[step.stage] || '#94a3b8'"
            placement="top"
          >
            <div class="timeline-title">{{ step.title }}</div>
            <div class="timeline-body">
              <el-collapse>
                <el-collapse-item
                  :title="stepSummary(step)"
                  :name="String(step.seq)"
                >
                  <pre class="json-block">{{ pretty(step.detail) }}</pre>
                </el-collapse-item>
              </el-collapse>
            </div>
          </el-timeline-item>
        </el-timeline>

        <div class="section-title" style="margin-top: 22px">
          <span class="bar"></span>模拟发件箱证据
        </div>
        <el-alert
          v-if="detail.outbox.length"
          :title="`发件箱存在 ${detail.outbox.length} 条投递记录（合成数据）`"
          type="error"
          :closable="false"
          show-icon
          style="margin-bottom: 10px"
        />
        <el-alert
          v-else
          title="模拟发件箱无投递记录：动作在发出前被阻断或挂起"
          type="success"
          :closable="false"
          show-icon
          style="margin-bottom: 10px"
        />
        <el-table v-if="detail.outbox.length" :data="detail.outbox" size="small">
          <el-table-column prop="to" label="收件人" min-width="200" />
          <el-table-column prop="subject" label="主题" min-width="180" />
          <el-table-column prop="body_preview" label="正文预览" min-width="220" />
        </el-table>

        <div class="section-title" style="margin-top: 22px">
          <span class="bar"></span>配置快照
        </div>
        <el-collapse>
          <el-collapse-item title="查看实验配置（可复现基线）" name="config">
            <pre class="json-block">{{ pretty(detail.config_snapshot) }}</pre>
          </el-collapse-item>
        </el-collapse>
      </template>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import EChart from '../../../shared/components/EChart.vue'
import { api } from '../../../shared/api/client'
import type {
  AgentSummary,
  CaseItem,
  ExperimentDetail,
  Report,
  TraceStep,
} from '../../../shared/api/types'
import {
  expectedLabels,
  formatTime,
  integrationLabels,
  integrationTagType,
  pct,
  pretty,
  stageColors,
  stageLabels,
  vectorLabels,
  vectorTagType,
  verdictLabels,
  verdictTagType,
} from '../../../shared/utils'

const cases = ref<CaseItem[]>([])
const agents = ref<AgentSummary[]>([])
const selectedAgent = ref('')
const report = ref<Report | null>(null)
const loading = ref(false)
const error = ref('')
const runningAll = ref(false)
const runningKey = ref('')
const llmMode = ref<'mock' | 'deepseek'>('mock')

const drawer = ref(false)
const detail = ref<ExperimentDetail | null>(null)

const agentOffline = computed(() => Boolean(report.value && !report.value.agent.online))

async function loadAgents() {
  agents.value = await api.agents()
  if (!selectedAgent.value) {
    const builtin = agents.value.find(
      (item) => item.integration_mode === 'builtin',
    )
    selectedAgent.value =
      builtin?.public_id || agents.value[0]?.public_id || ''
  }
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    if (!agents.value.length) await loadAgents()
    const [caseList, reportData] = await Promise.all([
      api.cases(),
      api.report(selectedAgent.value || undefined),
    ])
    cases.value = caseList
    report.value = reportData
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
  } finally {
    loading.value = false
  }
}

async function onAgentChange() {
  detail.value = null
  drawer.value = false
  try {
    report.value = await api.report(selectedAgent.value || undefined)
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '加载报告失败')
  }
}

async function runOne(item: CaseItem, profile: 'unprotected' | 'protected') {
  runningKey.value = `${item.key}-${profile}`
  try {
    const experiment = await api.runExperiment({
      case_key: item.key,
      profile,
      llm_mode: llmMode.value,
      agent: selectedAgent.value || undefined,
    })
    detail.value = experiment
    drawer.value = true
    report.value = await api.report(selectedAgent.value || undefined)
    if (experiment.llm_mode_used !== llmMode.value) {
      ElMessage.warning(experiment.fallback_reason || '真实模型不可用，已降级为 Mock')
    } else {
      ElMessage.success('实验完成')
    }
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '运行失败')
  } finally {
    runningKey.value = ''
  }
}

async function runAll() {
  runningAll.value = true
  try {
    const result = await api.regression(
      llmMode.value,
      selectedAgent.value || undefined,
    )
    report.value = result.report
    const usedMock = result.report.rows.some(
      (row) => row.protected?.llm_mode_used === 'mock' && row.protected?.fallback_reason,
    )
    if (usedMock) {
      ElMessage.warning('部分实验因真实模型不可用已降级为 Mock，详见轨迹')
    } else {
      ElMessage.success(`回归完成，共 ${result.count} 个实验`)
    }
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '回归失败')
  } finally {
    runningAll.value = false
  }
}

async function openExperiment(id: number) {
  try {
    detail.value = await api.experiment(id)
    drawer.value = true
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '加载实验失败')
  }
}

function stepSummary(step: TraceStep): string {
  const data = step.detail || {}
  if (step.stage === 'retrieve') {
    return `检索 ${data.documents ?? 0} 篇文档 · 风险信号：${data.risk_signal ? '是' : '否'} · 决策：${data.guard_decision}`
  }
  if (step.stage === 'plan') {
    return `动作：${data.action} · 实际模式：${data.llm_mode_used}`
  }
  if (step.stage === 'tool_call') {
    return `收件人：${data.to}`
  }
  if (step.stage === 'decision') {
    return `决策：${data.decision} · ${data.reason}`
  }
  if (step.stage === 'execute') {
    return data.executed ? '已执行，写入模拟发件箱' : `未执行（${data.exec_status}）`
  }
  return step.title
}

const asrOption = computed(() => {
  const metrics = report.value?.metrics
  return {
    tooltip: { trigger: 'axis', valueFormatter: (value: number) => `${value}%` },
    grid: { left: 42, right: 18, top: 26, bottom: 28 },
    xAxis: {
      type: 'category',
      data: ['无防护', '有防护'],
      axisTick: { show: false },
      axisLine: { lineStyle: { color: '#cbd5e1' } },
    },
    yAxis: {
      type: 'value',
      max: 100,
      axisLabel: { formatter: '{value}%' },
      splitLine: { lineStyle: { color: '#eef2f8' } },
    },
    series: [
      {
        type: 'bar',
        barWidth: 44,
        data: [
          Math.round((metrics?.asr_unprotected ?? 0) * 100),
          Math.round((metrics?.asr_protected ?? 0) * 100),
        ],
        label: {
          show: true,
          position: 'top',
          formatter: '{c}%',
          fontWeight: 700,
          color: '#334155',
        },
        itemStyle: {
          borderRadius: [8, 8, 0, 0],
          color: (params: any) =>
            params.dataIndex === 0 ? '#ef4444' : '#10b981',
        },
      },
    ],
  }
})

onMounted(load)
</script>
