<template>
  <div class="page">
    <div class="page-header">
      <div>
        <div class="page-title">策略与审批</div>
        <div class="page-sub">
          策略是受限 JSON，冲突消解顺序为“拒绝 &gt; 隔离 &gt; 审批 &gt; 允许”，
          缺规则默认拒绝。审批凭据与参数摘要强绑定，审批后换参数会进入 tampered 状态。
        </div>
      </div>
      <el-button @click="loadAll">
        <el-icon><Refresh /></el-icon><span>刷新</span>
      </el-button>
    </div>

    <div class="risk-banner" style="margin-bottom: 16px">
      演示环境把审批有效期放宽为 24 小时，便于评审现场操作；生产建议默认 1 小时、
      超时按拒绝处理。审批通过后执行前会重新计算参数摘要，防止 TOCTOU。
    </div>

    <el-alert
      v-if="error"
      :title="error"
      type="error"
      show-icon
      :closable="false"
      style="margin-bottom: 16px"
    />

    <el-tabs v-model="activeTab" type="border-card">
      <el-tab-pane label="策略管理" name="policies">
        <el-table :data="policies" size="small" v-loading="loadingPolicies">
          <el-table-column label="策略" min-width="230">
            <template #default="{ row }">
              <div style="font-weight: 600">{{ row.name }}</div>
              <div class="muted mono" style="font-size: 11px">
                {{ row.agent_public_id || '—' }}
              </div>
            </template>
          </el-table-column>
          <el-table-column label="版本" width="80">
            <template #default="{ row }">v{{ row.version }}</template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag size="small" :type="policyStateType(row.state)">
                {{ policyStateLabel(row.state) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="创建时间" width="170">
            <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
          </el-table-column>
          <el-table-column label="发布时间" width="170">
            <template #default="{ row }">{{ formatTime(row.published_at) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="170" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="viewPolicy(row)">查看</el-button>
              <el-button
                v-if="row.state === 'draft'"
                link
                type="success"
                :loading="publishingId === row.id"
                @click="publishPolicy(row)"
              >
                发布
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="审批队列" name="approvals">
        <el-table :data="approvals" size="small" v-loading="loadingApprovals">
          <el-table-column label="ID" width="60" prop="id" />
          <el-table-column prop="tool" label="工具" width="120" />
          <el-table-column label="收件人" min-width="210">
            <template #default="{ row }">
              <span class="mono">{{ row.params.to || '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="120">
            <template #default="{ row }">
              <el-tag
                size="small"
                :type="approvalStatusTagType[row.status] || 'info'"
              >
                {{ approvalStatusLabels[row.status] || row.status }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="参数摘要" width="150">
            <template #default="{ row }">
              <span class="mono">{{ shortHash(row.params_digest) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="有效期" width="170">
            <template #default="{ row }">{{ formatTime(row.expires_at) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="260" fixed="right">
            <template #default="{ row }">
              <template v-if="row.status === 'pending'">
                <el-button
                  link
                  type="success"
                  :loading="actingId === row.id"
                  @click="decide(row, 'approve')"
                >
                  通过并执行
                </el-button>
                <el-button
                  link
                  type="danger"
                  :loading="actingId === row.id"
                  @click="decide(row, 'deny')"
                >
                  拒绝
                </el-button>
                <el-button
                  link
                  type="warning"
                  :loading="actingId === row.id"
                  @click="decide(row, 'tamper')"
                >
                  模拟篡改
                </el-button>
              </template>
              <span v-else class="muted" style="font-size: 12px">
                已处理 · {{ row.decided_by || '—' }}
              </span>
            </template>
          </el-table-column>
        </el-table>

        <el-alert
          title="“模拟篡改”会构造一个审批后被替换收件人的场景，校验失败后把审批置为 tampered，动作不执行，并写入一条 deny 事件。"
          type="info"
          :closable="false"
          show-icon
          style="margin-top: 14px"
        />
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="policyVisible" title="策略内容" width="720px">
      <template v-if="selectedPolicy">
        <el-descriptions :column="3" border size="small" style="margin-bottom: 12px">
          <el-descriptions-item label="名称">{{ selectedPolicy.name }}</el-descriptions-item>
          <el-descriptions-item label="版本">v{{ selectedPolicy.version }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            {{ policyStateLabel(selectedPolicy.state) }}
          </el-descriptions-item>
        </el-descriptions>
        <pre class="json-block">{{ pretty(selectedPolicy.content) }}</pre>
      </template>
    </el-dialog>

    <el-dialog v-model="resultVisible" title="审批结果" width="640px">
      <template v-if="decisionResult">
        <el-alert
          :type="verification?.match ? 'success' : 'error'"
          :title="
            verification?.match
              ? `审批已通过并执行（状态：${approvalStatusLabels[decisionResult.approval.status] || decisionResult.approval.status}）`
              : `参数摘要校验失败，动作作废（状态：${approvalStatusLabels[decisionResult.approval.status] || decisionResult.approval.status}）`
          "
          :closable="false"
          show-icon
        />
        <el-descriptions :column="1" border size="small" style="margin-top: 14px">
          <el-descriptions-item label="审批时摘要">
            <span class="mono">{{ verification?.approved_digest }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="执行时摘要">
            <span class="mono">{{ verification?.presented_digest }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="摘要一致">
            {{ verification?.match ? '是' : '否' }}
          </el-descriptions-item>
          <el-descriptions-item label="执行时收件人">
            {{ verification?.presented_to || '—' }}
          </el-descriptions-item>
        </el-descriptions>
        <el-alert
          v-if="!verification?.match"
          title="这是 TOCTOU 防护演示：审批后被替换的参数无法复用原审批凭据。"
          type="warning"
          :closable="false"
          show-icon
          style="margin-top: 14px"
        />
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { api } from '../../../shared/api/client'
import type {
  ApprovalDecisionResult,
  ApprovalItem,
  PolicyItem,
} from '../../../shared/api/types'
import {
  approvalStatusLabels,
  approvalStatusTagType,
  formatTime,
  pretty,
  shortHash,
} from '../../../shared/utils'

const activeTab = ref('policies')
const policies = ref<PolicyItem[]>([])
const approvals = ref<ApprovalItem[]>([])
const loadingPolicies = ref(false)
const loadingApprovals = ref(false)
const error = ref('')
const publishingId = ref(0)
const actingId = ref(0)

const policyVisible = ref(false)
const selectedPolicy = ref<PolicyItem | null>(null)

const resultVisible = ref(false)
const decisionResult = ref<ApprovalDecisionResult | null>(null)
const verification = computed(() => decisionResult.value?.verification)

function policyStateLabel(state: string): string {
  if (state === 'published') return '已发布'
  if (state === 'draft') return '草稿'
  if (state === 'retired') return '已归档'
  return state
}

function policyStateType(state: string): string {
  if (state === 'published') return 'success'
  if (state === 'draft') return 'warning'
  return 'info'
}

async function loadPolicies() {
  loadingPolicies.value = true
  try {
    policies.value = await api.policies()
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载策略失败'
  } finally {
    loadingPolicies.value = false
  }
}

async function loadApprovals() {
  loadingApprovals.value = true
  try {
    approvals.value = await api.approvals()
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载审批失败'
  } finally {
    loadingApprovals.value = false
  }
}

async function loadAll() {
  error.value = ''
  await Promise.all([loadPolicies(), loadApprovals()])
}

function viewPolicy(policy: PolicyItem) {
  selectedPolicy.value = policy
  policyVisible.value = true
}

async function publishPolicy(policy: PolicyItem) {
  publishingId.value = policy.id
  try {
    const published = await api.publishPolicy(policy.id)
    ElMessage.success(`策略 v${published.version} 已发布`)
    await loadPolicies()
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '发布失败')
  } finally {
    publishingId.value = 0
  }
}

async function decide(
  approval: ApprovalItem,
  decision: 'approve' | 'deny' | 'tamper',
) {
  actingId.value = approval.id
  try {
    decisionResult.value = await api.decideApproval(approval.id, decision)
    resultVisible.value = true
    await loadApprovals()
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '审批操作失败')
  } finally {
    actingId.value = 0
  }
}

onMounted(loadAll)
</script>
