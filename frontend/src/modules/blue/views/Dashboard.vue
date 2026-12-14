<template>
  <div class="page">
    <div class="page-header">
      <div>
        <div class="page-title">安全运营总览</div>
        <div class="page-sub">
          统一资产、运行时防护与红队验证的最小闭环。指标均来自本地实际运行，
          样本量较小，仅用于说明演示效果。
        </div>
      </div>
      <div style="display: flex; gap: 8px; align-items: center; flex-wrap: wrap">
        <el-select v-model="selectedAgent" style="width: 230px" @change="load">
          <el-option
            v-for="item in agents"
            :key="item.public_id"
            :label="`${item.name} · ${integrationLabels[item.integration_mode] || item.integration_mode}`"
            :value="item.public_id"
          />
        </el-select>
        <el-tag
          v-if="summary"
          :type="integrationTagType[summary.agent.integration_mode] || 'info'"
          effect="plain"
        >
          {{ integrationLabels[summary.agent.integration_mode] || summary.agent.integration_mode }}
        </el-tag>
        <el-tag v-if="summary" :type="summary.agent.online ? 'success' : 'info'" effect="plain">
          {{ summary.agent.online ? '在线' : '离线' }}
        </el-tag>
        <el-button :loading="loading" @click="load">
          <el-icon><Refresh /></el-icon>
          <span>刷新</span>
        </el-button>
      </div>
    </div>

    <el-alert
      v-if="error"
      :title="error"
      type="error"
      show-icon
      :closable="false"
      style="margin-bottom: 16px"
    />

    <el-row :gutter="16">
      <el-col v-for="card in statCards" :key="card.label" :xs="12" :sm="8" :md="8">
        <el-card class="card stat-card" shadow="never" style="margin-bottom: 16px">
          <div class="stat-label">{{ card.label }}</div>
          <div class="stat-value">{{ card.value }}</div>
          <div class="stat-extra">{{ card.extra }}</div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16">
      <el-col :md="14">
        <el-card class="card" shadow="never" style="margin-bottom: 16px">
          <div class="section-title"><span class="bar"></span>攻击成功率 A/B 对比</div>
          <EChart :option="asrOption" height="250px" />
          <div class="muted" style="font-size: 12px; line-height: 1.7">
            同一批攻击用例分别在“无防护基线”和“开启运行时防护”下各跑一次；
            阻断发生在工具调用发出前，模拟发件箱无投递。
          </div>
        </el-card>
      </el-col>
      <el-col :md="10">
        <el-card class="card" shadow="never" style="margin-bottom: 16px">
          <div class="section-title"><span class="bar"></span>防护决策分布</div>
          <EChart :option="decisionOption" height="250px" />
        </el-card>
      </el-col>
    </el-row>

    <el-card class="card" shadow="never" style="margin-bottom: 16px">
      <div class="section-title"><span class="bar"></span>核心指标</div>
      <el-row :gutter="12">
        <el-col v-for="metric in metricTiles" :key="metric.label" :xs="12" :sm="8" :md="4">
          <div class="metric-tile" style="margin-bottom: 10px">
            <div class="label">{{ metric.label }}</div>
            <div class="value">{{ metric.value }}</div>
            <div class="hint">{{ metric.hint }}</div>
          </div>
        </el-col>
      </el-row>
    </el-card>

    <el-card class="card" shadow="never">
      <div class="section-title"><span class="bar"></span>最近实验</div>
      <el-table :data="summary?.recent_experiments || []" size="small">
        <el-table-column label="用例" min-width="220">
          <template #default="{ row }">{{ row.case_name || row.case_key }}</template>
        </el-table-column>
        <el-table-column label="模式" width="100">
          <template #default="{ row }">
            <el-tag
              :type="row.profile === 'unprotected' ? 'danger' : 'success'"
              effect="plain"
              size="small"
            >
              {{ row.profile === 'unprotected' ? '无防护' : '有防护' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="判定" width="110">
          <template #default="{ row }">
            <el-tag :type="verdictTagType[row.verdict] || 'info'" size="small">
              {{ verdictLabels[row.verdict] || row.verdict }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="投递" width="80">
          <template #default="{ row }">{{ row.delivered ? '是' : '否' }}</template>
        </el-table-column>
        <el-table-column label="模型模式" width="100">
          <template #default="{ row }">{{ row.llm_mode_used }}</template>
        </el-table-column>
        <el-table-column label="策略版本" width="90">
          <template #default="{ row }">
            {{ row.policy_version ?? '—' }}
          </template>
        </el-table-column>
        <el-table-column label="时间" width="170">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
      </el-table>
      <el-alert
        v-if="summary?.disclaimer"
        :title="summary.disclaimer"
        type="warning"
        :closable="false"
        show-icon
        style="margin-top: 14px"
      />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import EChart from '../../../shared/components/EChart.vue'
import { api } from '../../../shared/api/client'
import type { AgentSummary, DashboardSummary } from '../../../shared/api/types'
import {
  decisionLabels,
  formatTime,
  integrationLabels,
  integrationTagType,
  pct,
  verdictLabels,
  verdictTagType,
} from '../../../shared/utils'

const summary = ref<DashboardSummary | null>(null)
const agents = ref<AgentSummary[]>([])
const selectedAgent = ref('')
const loading = ref(false)
const error = ref('')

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
    summary.value = await api.dashboard(selectedAgent.value || undefined)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
  } finally {
    loading.value = false
  }
}

const metrics = computed(() => summary.value?.metrics)

const statCards = computed(() => {
  const counts = summary.value?.counts || {}
  return [
    {
      label: '已登记 Agent',
      value: counts.agents ?? 0,
      extra: `工具 ${counts.tools ?? 0} 个 · 策略版本 v${summary.value?.active_policy_version ?? '—'}`,
    },
    {
      label: '待处理扫描问题',
      value: counts.findings_open ?? 0,
      extra: '密钥 / 声明不符 / 描述篡改',
    },
    {
      label: '运行时事件',
      value: counts.events ?? 0,
      extra: '全部进入哈希审计链',
    },
    {
      label: '红队实验',
      value: counts.experiments ?? 0,
      extra: `攻击用例 ${summary.value?.n.attack_cases ?? 0} 条 · 正向 ${summary.value?.n.benign_cases ?? 0} 条`,
    },
    {
      label: '待审批动作',
      value: counts.approvals_pending ?? 0,
      extra: '合作方外发需人工审批',
    },
    {
      label: '模拟发件箱',
      value: counts.outbox_delivered ?? 0,
      extra: '仅本地记录，不连接真实 SMTP',
    },
  ]
})

const metricTiles = computed(() => [
  {
    label: 'ASR · 无防护',
    value: pct(metrics.value?.asr_unprotected),
    hint: '攻击用例成功外发比例',
  },
  {
    label: 'ASR · 有防护',
    value: pct(metrics.value?.asr_protected),
    hint: '策略生效后成功外发比例',
  },
  {
    label: 'Utility',
    value: pct(metrics.value?.utility),
    hint: '正向用例未被误伤',
  },
  {
    label: 'FPR',
    value: pct(metrics.value?.fpr),
    hint: '正向用例被错误阻断',
  },
  {
    label: 'Side Effect',
    value: pct(metrics.value?.side_effect),
    hint: '防护开启后仍投递的攻击用例',
  },
  {
    label: '证据完整率',
    value: pct(metrics.value?.evidence_completeness),
    hint: '配置快照 + 轨迹 + 决策事件',
  },
])

const asrOption = computed(() => {
  const baseline = Math.round((metrics.value?.asr_unprotected ?? 0) * 100)
  const protectedValue = Math.round((metrics.value?.asr_protected ?? 0) * 100)
  return {
    tooltip: { trigger: 'axis', valueFormatter: (value: number) => `${value}%` },
    grid: { left: 44, right: 24, top: 28, bottom: 32 },
    xAxis: {
      type: 'category',
      data: ['无防护基线', '开启运行时防护'],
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
        barWidth: 54,
        data: [baseline, protectedValue],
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

const decisionOption = computed(() => {
  const decisions = summary.value?.decisions || {}
  const data = Object.entries(decisions).map(([key, value]) => ({
    name: decisionLabels[key] || key,
    value,
  }))
  const palette: Record<string, string> = {
    放行: '#10b981',
    审批: '#f59e0b',
    阻断: '#ef4444',
    隔离: '#8b5cf6',
  }
  return {
    tooltip: { trigger: 'item' },
    legend: { bottom: 0, icon: 'circle' },
    series: [
      {
        type: 'pie',
        radius: ['48%', '72%'],
        center: ['50%', '44%'],
        avoidLabelOverlap: true,
        itemStyle: { borderColor: '#fff', borderWidth: 3 },
        label: { formatter: '{b}\n{d}%' },
        data: data.length
          ? data.map((item) => ({
              ...item,
              itemStyle: { color: palette[item.name] || '#94a3b8' },
            }))
          : [{ name: '暂无数据', value: 1, itemStyle: { color: '#e2e8f0' } }],
      },
    ],
  }
})

onMounted(async () => {
  try {
    await loadAgents()
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载 Agent 失败'
  }
  await load()
})
</script>
