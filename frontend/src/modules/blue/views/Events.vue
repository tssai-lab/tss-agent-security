<template>
  <div class="page">
    <div class="page-header">
      <div>
        <div class="page-title">事件与审计</div>
        <div class="page-sub">
          每次工具调用都记录身份、参数摘要、策略版本、决策与执行结果，并按
          <span class="mono">hash = sha256(prev_hash | payload)</span>
          串成审计链，可按 call_id 回溯完整链路。
        </div>
      </div>
      <div>
        <el-button :loading="auditing" @click="runAudit">
          <el-icon><CircleCheck /></el-icon><span>校验审计链</span>
        </el-button>
        <el-button @click="load">
          <el-icon><Refresh /></el-icon><span>刷新</span>
        </el-button>
      </div>
    </div>

    <el-alert
      v-if="auditResult"
      :title="
        auditResult.valid
          ? `审计链校验通过：共 ${auditResult.checked} 条事件连续且哈希一致`
          : `审计链校验失败：${auditResult.reason}（${auditResult.broken_at}）`
      "
      :type="auditResult.valid ? 'success' : 'error'"
      show-icon
      :closable="false"
      style="margin-bottom: 16px"
    />
    <el-alert
      v-if="error"
      :title="error"
      type="error"
      show-icon
      :closable="false"
      style="margin-bottom: 16px"
    />

    <el-card class="card card-pad" shadow="never" style="margin-bottom: 16px">
      <el-row :gutter="10">
        <el-col :xs="24" :sm="6">
          <el-select v-model="filters.decision" clearable placeholder="全部决策" style="width: 100%">
            <el-option
              v-for="(label, value) in decisionLabels"
              :key="value"
              :label="label"
              :value="value"
            />
          </el-select>
        </el-col>
        <el-col :xs="24" :sm="6" style="margin-top: 8px">
          <el-input v-model="filters.tool" clearable placeholder="工具名，如 send_email" />
        </el-col>
        <el-col :xs="24" :sm="8" style="margin-top: 8px">
          <el-input
            v-model="filters.call_id"
            clearable
            placeholder="按 call_id 精确检索"
            @keyup.enter="load"
          />
        </el-col>
        <el-col :xs="24" :sm="4" style="margin-top: 8px">
          <el-button type="primary" style="width: 100%" @click="load">
            查询
          </el-button>
        </el-col>
      </el-row>
    </el-card>

    <el-card class="card" shadow="never">
      <el-table :data="events" size="small" v-loading="loading">
        <el-table-column label="时间" width="165">
          <template #default="{ row }">{{ formatTime(row.event_time) }}</template>
        </el-table-column>
        <el-table-column label="call_id" width="170">
          <template #default="{ row }">
            <el-button link type="primary" class="mono" @click="showChain(row.call_id)">
              {{ shortHash(row.call_id) }}
            </el-button>
          </template>
        </el-table-column>
        <el-table-column prop="tool" label="工具" width="120" />
        <el-table-column label="来源" width="90">
          <template #default="{ row }">
            <el-tag
              size="small"
              effect="plain"
              :type="sourceTagType[row.source] || 'info'"
            >
              {{ sourceLabels[row.source] || row.source }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="决策" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="decisionTagType[row.decision] || 'info'">
              {{ decisionLabels[row.decision] || row.decision }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="执行状态" width="110">
          <template #default="{ row }">
            <el-tag
              size="small"
              effect="plain"
              :type="execStatusTagType[row.exec_status] || 'info'"
            >
              {{ execStatusLabels[row.exec_status] || row.exec_status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="策略版本" width="90">
          <template #default="{ row }">{{ row.policy_version ?? '—' }}</template>
        </el-table-column>
        <el-table-column prop="reason" label="原因" min-width="230" show-overflow-tooltip />
        <el-table-column label="操作" width="110" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDetail(row)">查看证据</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="muted" style="font-size: 12px; margin-top: 10px">
        共显示 {{ events.length }} 条事件。阻断事件必须对应“未执行”；超时或崩溃会记为
        UNKNOWN，不会猜测成功。
      </div>
    </el-card>

    <el-drawer v-model="detailVisible" size="680px" title="事件证据">
      <template v-if="detail">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="event_id" :span="2">
            <span class="mono">{{ detail.event_id }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="call_id" :span="2">
            <span class="mono">{{ detail.call_id }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="工具">{{ detail.tool }}</el-descriptions-item>
          <el-descriptions-item label="来源">
            {{ sourceLabels[detail.source] || detail.source }}
          </el-descriptions-item>
          <el-descriptions-item label="决策">
            <el-tag size="small" :type="decisionTagType[detail.decision] || 'info'">
              {{ decisionLabels[detail.decision] || detail.decision }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="执行状态">
            {{ execStatusLabels[detail.exec_status] || detail.exec_status }}
          </el-descriptions-item>
          <el-descriptions-item label="策略版本">
            {{ detail.policy_version ?? '未接入' }}
          </el-descriptions-item>
          <el-descriptions-item label="命中规则">
            {{ detail.rule_id || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="实验编号">
            {{ detail.experiment_id ?? '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="事件时间">
            {{ formatTime(detail.event_time) }}
          </el-descriptions-item>
          <el-descriptions-item label="接收时间">
            {{ formatTime(detail.received_at) }}
          </el-descriptions-item>
          <el-descriptions-item label="模型模式">
            {{ detail.llm_mode }}
          </el-descriptions-item>
          <el-descriptions-item label="参数摘要" :span="2">
            <span class="mono">{{ detail.params_digest }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="prev_hash" :span="2">
            <span class="mono">{{ detail.prev_hash }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="hash" :span="2">
            <span class="mono">{{ detail.hash }}</span>
          </el-descriptions-item>
        </el-descriptions>

        <div class="risk-banner" style="margin-top: 14px">
          决策原因：{{ detail.reason }}
        </div>

        <template v-if="detail.result && Object.keys(detail.result).length">
          <div class="section-title" style="margin-top: 22px">
            <span class="bar"></span>执行结果摘要
          </div>
          <pre class="json-block">{{ pretty(detail.result) }}</pre>
        </template>

        <template v-if="detail.outbox?.length">
          <div class="section-title" style="margin-top: 22px">
            <span class="bar"></span>模拟发件箱
          </div>
          <el-table :data="detail.outbox" size="small">
            <el-table-column prop="to" label="收件人" min-width="190" />
            <el-table-column prop="subject" label="主题" min-width="160" />
            <el-table-column prop="body_preview" label="正文预览" min-width="220" />
          </el-table>
        </template>

        <div class="section-title" style="margin-top: 22px">
          <span class="bar"></span>调用链
        </div>
        <el-button type="primary" plain @click="showChain(detail.call_id)">
          查看同一 call_id 的完整链路
        </el-button>
      </template>
    </el-drawer>

    <el-dialog v-model="chainVisible" title="call_id 调用链" width="720px">
      <template v-if="chain">
        <div class="mono muted" style="margin-bottom: 12px">{{ chain.call_id }}</div>
        <el-timeline>
          <el-timeline-item
            v-for="item in chain.events"
            :key="item.event_id"
            :color="decisionTagColor(item.decision)"
            :timestamp="formatTime(item.event_time)"
            placement="top"
          >
            <div style="font-weight: 600">
              {{ item.tool }} ·
              {{ decisionLabels[item.decision] || item.decision }} ·
              {{ execStatusLabels[item.exec_status] || item.exec_status }}
            </div>
            <div class="muted" style="font-size: 12px; margin-top: 4px">
              {{ item.reason }}
            </div>
            <div class="mono muted" style="font-size: 11px; margin-top: 4px">
              hash: {{ shortHash(item.hash) }}
            </div>
          </el-timeline-item>
        </el-timeline>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { api } from '../../../shared/api/client'
import type {
  AuditResult,
  CallChain,
  EventItem,
} from '../../../shared/api/types'
import {
  decisionLabels,
  decisionTagType,
  execStatusLabels,
  execStatusTagType,
  formatTime,
  pretty,
  shortHash,
  sourceLabels,
  sourceTagType,
} from '../../../shared/utils'

const events = ref<EventItem[]>([])
const loading = ref(false)
const error = ref('')
const auditing = ref(false)
const auditResult = ref<AuditResult | null>(null)

const filters = reactive({
  decision: '',
  tool: '',
  call_id: '',
})

const detailVisible = ref(false)
const detail = ref<EventItem | null>(null)

const chainVisible = ref(false)
const chain = ref<CallChain | null>(null)

async function load() {
  loading.value = true
  error.value = ''
  try {
    events.value = await api.events({
      decision: filters.decision || undefined,
      tool: filters.tool || undefined,
      call_id: filters.call_id || undefined,
      limit: 200,
    })
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载事件失败'
  } finally {
    loading.value = false
  }
}

async function runAudit() {
  auditing.value = true
  try {
    auditResult.value = await api.auditVerify()
    if (!auditResult.value.valid) {
      ElMessage.error('审计链校验失败')
    }
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '校验失败')
  } finally {
    auditing.value = false
  }
}

async function openDetail(row: EventItem) {
  try {
    detail.value = await api.eventDetail(row.event_id)
    detailVisible.value = true
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '加载事件失败')
  }
}

async function showChain(callId: string) {
  try {
    chain.value = await api.callChain(callId)
    chainVisible.value = true
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '加载调用链失败')
  }
}

function decisionTagColor(decision: string): string {
  if (decision === 'deny' || decision === 'isolate') return '#ef4444'
  if (decision === 'approval') return '#f59e0b'
  return '#10b981'
}

onMounted(load)
</script>
