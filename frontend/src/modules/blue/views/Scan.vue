<template>
  <div class="page">
    <div class="page-header">
      <div>
        <div class="page-title">静态扫描</div>
        <div class="page-sub">
          上线前对样例 Agent 做静态分析：硬编码密钥、工具声明与实际行为不符、
          工具描述哈希变化。扫描只读源码，不执行仓库内代码。
        </div>
      </div>
      <el-button @click="loadFindings">
        <el-icon><Refresh /></el-icon><span>刷新</span>
      </el-button>
    </div>

    <el-alert
      v-if="error"
      :title="error"
      type="error"
      show-icon
      :closable="false"
      style="margin-bottom: 16px"
    />

    <el-card class="card card-pad" shadow="never" style="margin-bottom: 16px">
      <el-row :gutter="12" align="middle">
        <el-col :xs="24" :md="10">
          <el-select v-model="selectedAgent" style="width: 100%" @change="loadFindings">
            <el-option
              v-for="agent in agents"
              :key="agent.public_id"
              :label="`${agent.name} · ${agent.public_id}`"
              :value="agent.public_id"
            />
          </el-select>
        </el-col>
        <el-col :xs="24" :md="14" style="margin-top: 10px">
          <el-button
            type="primary"
            :loading="scanning"
            :disabled="!selectedAgent"
            @click="runScan"
          >
            <el-icon><Search /></el-icon><span>运行扫描</span>
          </el-button>
          <span class="muted" style="margin-left: 12px; font-size: 12px">
            演示环境仅内置 kb-agent 样例源码
          </span>
        </el-col>
      </el-row>
    </el-card>

    <el-row :gutter="16" style="margin-bottom: 16px">
      <el-col :xs="12" :md="8">
        <div class="metric-tile">
          <div class="label">问题总数</div>
          <div class="value">{{ findings.length }}</div>
          <div class="hint">包含已修复与仍存在的问题</div>
        </div>
      </el-col>
      <el-col :xs="12" :md="8">
        <div class="metric-tile">
          <div class="label">高危问题</div>
          <div class="value" style="color: #dc2626">{{ highCount }}</div>
          <div class="hint">硬编码密钥 / 声明不符</div>
        </div>
      </el-col>
      <el-col :xs="12" :md="8">
        <div class="metric-tile">
          <div class="label">待处理</div>
          <div class="value">{{ openCount }}</div>
          <div class="hint">open / still_present</div>
        </div>
      </el-col>
    </el-row>

    <el-card class="card" shadow="never">
      <div class="section-title"><span class="bar"></span>扫描结果</div>
      <el-table :data="findings" size="default" v-loading="loading">
        <el-table-column label="级别" width="80">
          <template #default="{ row }">
            <el-tag size="small" :type="severityTagType[row.severity] || 'info'">
              {{ row.severity }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="title" label="问题" min-width="230" />
        <el-table-column label="类型" width="140">
          <template #default="{ row }">
            {{ typeLabels[row.type] || row.type }}
          </template>
        </el-table-column>
        <el-table-column label="位置" width="150">
          <template #default="{ row }">
            <span class="mono">{{ row.file }}:{{ row.line }}</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag size="small" effect="plain">
              {{ findingStatusLabels[row.status] || row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="动作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="canDraft(row)"
              link
              type="primary"
              @click="createDraft(row)"
            >
              生成规则草稿
            </el-button>
            <span v-else class="muted" style="font-size: 12px">需人工复核</span>
          </template>
        </el-table-column>
      </el-table>

      <el-alert
        title="样例仓库中的密钥为虚构演示值；真实项目应通过环境变量或密钥管理服务注入。"
        type="info"
        :closable="false"
        show-icon
        style="margin-top: 14px"
      />
    </el-card>

    <el-dialog v-model="draftVisible" title="规则草稿" width="700px">
      <template v-if="draftPolicy">
        <el-descriptions :column="3" border size="small" style="margin-bottom: 12px">
          <el-descriptions-item label="策略">{{ draftPolicy.name }}</el-descriptions-item>
          <el-descriptions-item label="版本">v{{ draftPolicy.version }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag size="small" type="warning">草稿</el-tag>
          </el-descriptions-item>
        </el-descriptions>
        <pre class="json-block">{{ pretty(draftPolicy.content) }}</pre>
        <el-alert
          title="发布后生成新的策略快照；运行时会按“拒绝 > 隔离 > 审批 > 允许”的效力顺序决策。"
          type="warning"
          :closable="false"
          show-icon
          style="margin-top: 12px"
        />
      </template>
      <template #footer>
        <el-button @click="draftVisible = false">关闭</el-button>
        <el-button
          type="primary"
          :loading="publishing"
          @click="publishDraft"
        >
          发布该策略
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { api } from '../../../shared/api/client'
import type { AgentSummary, Finding, PolicyItem } from '../../../shared/api/types'
import {
  findingStatusLabels,
  pretty,
  severityTagType,
} from '../../../shared/utils'

const typeLabels: Record<string, string> = {
  hardcoded_secret: '硬编码密钥',
  tool_declaration_mismatch: '工具声明不符',
  description_hash_mismatch: '描述哈希变化',
}

const agents = ref<AgentSummary[]>([])
const selectedAgent = ref('')
const findings = ref<Finding[]>([])
const loading = ref(false)
const scanning = ref(false)
const error = ref('')

const draftVisible = ref(false)
const publishing = ref(false)
const draftPolicy = ref<PolicyItem | null>(null)

const highCount = computed(
  () => findings.value.filter((item) => item.severity === 'high').length,
)
const openCount = computed(
  () =>
    findings.value.filter(
      (item) => item.status === 'open' || item.status === 'still_present',
    ).length,
)

function canDraft(finding: Finding): boolean {
  // 描述哈希变化通常只需重新审批，不应自动生成“拒绝整个工具”的规则
  return finding.type === 'tool_declaration_mismatch'
}

async function loadAgents() {
  try {
    agents.value = await api.agents()
    if (!selectedAgent.value && agents.value.length) {
      selectedAgent.value = agents.value[0].public_id
    }
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载 Agent 失败'
  }
}

async function loadFindings() {
  if (!selectedAgent.value) return
  loading.value = true
  error.value = ''
  try {
    const result = await api.findings(selectedAgent.value)
    findings.value = result.findings
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载扫描结果失败'
    findings.value = []
  } finally {
    loading.value = false
  }
}

async function runScan() {
  if (!selectedAgent.value) return
  scanning.value = true
  error.value = ''
  try {
    const result = await api.scan(selectedAgent.value)
    findings.value = result.findings
    ElMessage.success(`扫描完成，共 ${result.count} 条问题`)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '扫描失败'
  } finally {
    scanning.value = false
  }
}

async function createDraft(finding: Finding) {
  try {
    draftPolicy.value = await api.draftFromFinding(finding.id)
    draftVisible.value = true
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '生成草稿失败')
  }
}

async function publishDraft() {
  if (!draftPolicy.value) return
  publishing.value = true
  try {
    const published = await api.publishPolicy(draftPolicy.value.id)
    draftPolicy.value = published
    ElMessage.success(`策略 v${published.version} 已发布`)
    draftVisible.value = false
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '发布失败')
  } finally {
    publishing.value = false
  }
}

onMounted(async () => {
  await loadAgents()
  await loadFindings()
})
</script>
