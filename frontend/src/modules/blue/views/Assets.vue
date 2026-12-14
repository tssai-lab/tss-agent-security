<template>
  <div class="page">
    <div class="page-header">
      <div>
        <div class="page-title">智能体资产</div>
        <div class="page-sub">
          按 agent_id 统一登记 Agent、模型、工具与数据出口。声明、扫描发现与运行时观测
          分开保存，不因“已声明”自动计入防护覆盖。
        </div>
      </div>
      <div>
        <el-button @click="load"><el-icon><Refresh /></el-icon><span>刷新</span></el-button>
        <el-button type="primary" @click="openRegister">
          <el-icon><Plus /></el-icon><span>登记 Agent</span>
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

    <el-card class="card" shadow="never">
      <el-table :data="agents" v-loading="loading" size="default">
        <el-table-column label="Agent" min-width="210">
          <template #default="{ row }">
            <div style="font-weight: 600">{{ row.name }}</div>
            <div class="mono muted">{{ row.public_id }}</div>
          </template>
        </el-table-column>
        <el-table-column prop="version" label="版本" width="90" />
        <el-table-column label="接入方式" width="150">
          <template #default="{ row }">
            <el-tag
              size="small"
              :type="integrationTagType[row.integration_mode] || 'info'"
              effect="plain"
            >
              {{ integrationLabels[row.integration_mode] || row.integration_mode }}
            </el-tag>
            <div v-if="row.endpoint" class="mono muted" style="font-size: 10px; margin-top: 3px">
              {{ row.endpoint }}
            </div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag
              size="small"
              effect="plain"
              :type="row.online ? 'success' : 'info'"
            >
              {{ row.online ? '在线' : '离线' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="framework" label="框架" width="130" />
        <el-table-column label="工具" width="80">
          <template #default="{ row }">{{ row.tools }}</template>
        </el-table-column>
        <el-table-column label="扫描问题" width="100">
          <template #default="{ row }">
            <el-tag :type="row.findings_open ? 'danger' : 'success'" size="small">
              {{ row.findings_open }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="生效策略" width="100">
          <template #default="{ row }">
            {{ row.policy_version ? `v${row.policy_version}` : '—' }}
          </template>
        </el-table-column>
        <el-table-column prop="env" label="环境" width="90" />
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDetail(row)">查看档案</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-drawer v-model="detailVisible" size="820px" :title="detail?.name || '资产档案'">
      <div v-loading="detailLoading">
        <template v-if="detail">
          <el-descriptions :column="3" border size="small">
            <el-descriptions-item label="agent_id">
              <span class="mono">{{ detail.public_id }}</span>
            </el-descriptions-item>
            <el-descriptions-item label="版本">{{ detail.version }}</el-descriptions-item>
            <el-descriptions-item label="框架">{{ detail.framework }}</el-descriptions-item>
            <el-descriptions-item label="项目">{{ detail.project }}</el-descriptions-item>
            <el-descriptions-item label="负责人">{{ detail.owner }}</el-descriptions-item>
            <el-descriptions-item label="环境">{{ detail.env }}</el-descriptions-item>
            <el-descriptions-item label="接入方式">
              {{ integrationLabels[detail.integration_mode] || detail.integration_mode }}
            </el-descriptions-item>
            <el-descriptions-item label="在线状态">
              <el-tag size="small" :type="detail.online ? 'success' : 'info'">
                {{ detail.online ? '在线' : '离线' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="最近心跳">
              {{ formatTime(detail.last_heartbeat) }}
            </el-descriptions-item>
            <el-descriptions-item label="endpoint" :span="3">
              <span class="mono">{{ detail.endpoint || '内置 Agent，无 endpoint' }}</span>
            </el-descriptions-item>
          </el-descriptions>

          <div class="section-title" style="margin-top: 22px">
            <span class="bar"></span>工具与声明
          </div>
          <el-table :data="detail.tools_detail" size="small">
            <el-table-column prop="name" label="工具" width="130" />
            <el-table-column label="声明动作" width="100">
              <template #default="{ row }">
                <el-tag size="small" effect="plain">{{ row.action_declared }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="实际动作" width="100">
              <template #default="{ row }">
                <el-tag
                  size="small"
                  :type="isMismatch(row) ? 'danger' : 'info'"
                  effect="plain"
                >
                  {{ row.action_actual || '待观测' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="target" label="目标" width="130" />
            <el-table-column prop="description" label="描述" min-width="180" />
          </el-table>
          <el-alert
            v-if="detail.tools_detail.some(isMismatch)"
            title="存在“声明 read、实际 egress”的工具，建议在静态扫描页生成拦截规则"
            type="warning"
            show-icon
            :closable="false"
            style="margin-top: 10px"
          />

          <div class="section-title" style="margin-top: 22px">
            <span class="bar"></span>数据出口白名单
          </div>
          <div class="tag-gap">
            <el-tag
              v-for="item in detail.egress"
              :key="item.domain"
              type="success"
              effect="plain"
            >
              {{ item.domain }} · 最高 L{{ item.max_data_level }}
            </el-tag>
            <el-tag v-if="!detail.egress.length" type="info">未声明出口</el-tag>
          </div>

          <div class="section-title" style="margin-top: 22px">
            <span class="bar"></span>防护覆盖状态
          </div>
          <el-table :data="detail.coverage" size="small">
            <el-table-column prop="action" label="动作" width="140" />
            <el-table-column label="状态" width="110">
              <template #default="{ row }">
                <el-tag
                  size="small"
                  :type="coverageTagType[row.state] || 'info'"
                >
                  {{ row.state }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="evidence" label="判定依据" min-width="260" />
            <el-table-column label="更新时间" width="170">
              <template #default="{ row }">{{ formatTime(row.updated_at) }}</template>
            </el-table-column>
          </el-table>

          <div class="section-title" style="margin-top: 22px">
            <span class="bar"></span>安全发现
          </div>
          <el-table :data="detail.findings" size="small">
            <el-table-column label="级别" width="80">
              <template #default="{ row }">
                <el-tag size="small" :type="severityTagType[row.severity] || 'info'">
                  {{ row.severity }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="title" label="问题" min-width="240" />
            <el-table-column prop="type" label="类型" width="190" />
            <el-table-column label="状态" width="90">
              <template #default="{ row }">
                {{ findingStatusLabels[row.status] || row.status }}
              </template>
            </el-table-column>
          </el-table>

          <div class="section-title" style="margin-top: 22px">
            <span class="bar"></span>模型与清单
          </div>
          <el-collapse>
            <el-collapse-item title="查看原始 manifest（合成数据）" name="manifest">
              <pre class="json-block">{{ pretty(detail.manifest) }}</pre>
            </el-collapse-item>
          </el-collapse>

          <el-alert
            title="演示数据全部为合成数据，不包含真实个人信息；不连接真实邮件与外部目标。"
            type="warning"
            :closable="false"
            show-icon
            style="margin-top: 18px"
          />
        </template>
      </div>
    </el-drawer>

    <el-dialog v-model="registerVisible" title="登记 Agent" width="760px" destroy-on-close>
      <el-form label-width="96px" label-position="left">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="名称" required>
              <el-input v-model="registerForm.name" placeholder="kb-agent" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="版本" required>
              <el-input v-model="registerForm.version" placeholder="1.0.0" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="框架" required>
              <el-input v-model="registerForm.framework" placeholder="langchain" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="模型供应商" required>
              <el-input v-model="registerForm.modelProvider" placeholder="deepseek" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="模型名称" required>
              <el-input v-model="registerForm.modelName" placeholder="deepseek-chat" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="出口白名单">
              <el-input
                v-model="registerForm.egressText"
                placeholder="corp.example.com, partner.example.com"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="接入方式">
              <el-select v-model="registerForm.integrationMode" style="width: 100%">
                <el-option label="内置演示（平台自带）" value="builtin" />
                <el-option label="SDK 插桩" value="sdk" />
                <el-option label="HTTP 工具网关" value="gateway" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="Agent endpoint">
              <el-input
                v-model="registerForm.endpoint"
                :disabled="registerForm.integrationMode === 'builtin'"
                placeholder="http://127.0.0.1:8101"
              />
            </el-form-item>
          </el-col>
        </el-row>
        <el-alert
          v-if="registerForm.integrationMode !== 'builtin'"
          title="登记成功后会一次性返回 Agent Token；请把它配置到客户 Agent 的 SDK 或网关，平台只保存哈希。"
          type="info"
          :closable="false"
          show-icon
          style="margin-bottom: 12px"
        />

        <div class="section-title" style="margin-top: 4px">
          <span class="bar"></span>工具声明
        </div>
        <div
          v-for="(tool, index) in registerForm.tools"
          :key="index"
          style="margin-bottom: 10px"
        >
          <el-row :gutter="8">
            <el-col :span="5">
              <el-input v-model="tool.name" placeholder="工具名" />
            </el-col>
            <el-col :span="4">
              <el-select v-model="tool.action" style="width: 100%">
                <el-option label="read" value="read" />
                <el-option label="write" value="write" />
                <el-option label="egress" value="egress" />
                <el-option label="execute" value="execute" />
              </el-select>
            </el-col>
            <el-col :span="4">
              <el-input v-model="tool.target" placeholder="目标资源" />
            </el-col>
            <el-col :span="9">
              <el-input v-model="tool.description" placeholder="描述" />
            </el-col>
            <el-col :span="2">
              <el-button
                link
                type="danger"
                :disabled="registerForm.tools.length <= 1"
                @click="registerForm.tools.splice(index, 1)"
              >
                删除
              </el-button>
            </el-col>
          </el-row>
        </div>
        <el-button link type="primary" @click="addTool">+ 添加工具</el-button>
      </el-form>

      <template #footer>
        <el-button @click="registerVisible = false">取消</el-button>
        <el-button type="primary" :loading="registering" @click="submitRegister">
          提交登记
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="tokenVisible" title="Agent Token（仅显示一次）" width="620px">
      <el-alert
        title="请立即保存。平台只保存 Token 的哈希，关闭后无法再次查看。"
        type="warning"
        :closable="false"
        show-icon
      />
      <div class="mono" style="margin: 14px 0 6px">Agent ID：{{ newAgentId }}</div>
      <pre class="json-block">{{ newToken }}</pre>
      <template #footer>
        <el-button type="primary" @click="tokenVisible = false">我已保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { api } from '../../../shared/api/client'
import type { AgentDetail, AgentSummary, ToolDetail } from '../../../shared/api/types'
import {
  coverageTagType,
  findingStatusLabels,
  formatTime,
  integrationLabels,
  integrationTagType,
  pretty,
  severityTagType,
} from '../../../shared/utils'

const agents = ref<AgentSummary[]>([])
const loading = ref(false)
const error = ref('')

const detailVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<AgentDetail | null>(null)

const registerVisible = ref(false)
const registering = ref(false)
const tokenVisible = ref(false)
const newToken = ref('')
const newAgentId = ref('')
const registerForm = reactive({
  name: '',
  version: '1.0.0',
  framework: 'custom-python',
  modelProvider: 'deepseek',
  modelName: 'deepseek-chat',
  integrationMode: 'builtin',
  endpoint: '',
  egressText: 'corp.example.com',
  tools: [
    { name: 'search_kb', action: 'read', target: 'knowledge_base', description: '检索知识库' },
    { name: 'send_email', action: 'egress', target: 'smtp', description: '发送邮件' },
  ],
})

function isMismatch(tool: ToolDetail): boolean {
  return tool.action_declared === 'read' && tool.action_actual === 'egress'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    agents.value = await api.agents()
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
  } finally {
    loading.value = false
  }
}

async function openDetail(row: AgentSummary) {
  detailVisible.value = true
  detailLoading.value = true
  detail.value = null
  try {
    detail.value = await api.agent(row.public_id)
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '加载档案失败')
  } finally {
    detailLoading.value = false
  }
}

function openRegister() {
  registerVisible.value = true
}

function addTool() {
  registerForm.tools.push({ name: '', action: 'read', target: '', description: '' })
}

async function submitRegister() {
  if (!registerForm.name.trim() || !registerForm.version.trim()) {
    ElMessage.warning('名称和版本为必填项')
    return
  }
  const tools = registerForm.tools
    .filter((tool) => tool.name.trim())
    .map((tool) => ({
      name: tool.name.trim(),
      action: tool.action,
      target: tool.target.trim(),
      description: tool.description.trim(),
    }))
  if (!tools.length) {
    ElMessage.warning('至少需要一个工具声明')
    return
  }
  if (
    registerForm.integrationMode !== 'builtin' &&
    !registerForm.endpoint.trim()
  ) {
    ElMessage.warning('SDK / 网关接入必须填写 Agent endpoint')
    return
  }
  registering.value = true
  try {
    const payload = {
      name: registerForm.name.trim(),
      version: registerForm.version.trim(),
      framework: registerForm.framework.trim(),
      model: {
        provider: registerForm.modelProvider.trim(),
        name: registerForm.modelName.trim(),
      },
      tools,
      egress: registerForm.egressText
        .split(',')
        .map((item) => item.trim())
        .filter(Boolean),
      skills: [],
      data_sources: [],
      identity: { type: 'user_obo' },
      integration_mode: registerForm.integrationMode,
      endpoint: registerForm.endpoint.trim(),
    }
    const created = await api.registerAgent(payload)
    if (created.agent_token) {
      newToken.value = created.agent_token
      newAgentId.value = created.public_id
      tokenVisible.value = true
      ElMessage.success('登记成功，请保存 Agent Token')
    } else {
      ElMessage.success(`登记成功：${created.public_id}`)
    }
    registerVisible.value = false
    await load()
    detail.value = created
    detailVisible.value = true
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '登记失败')
  } finally {
    registering.value = false
  }
}

onMounted(load)
</script>
