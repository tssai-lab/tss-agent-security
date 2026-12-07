import type {
  AgentDetail,
  AgentSummary,
  ApprovalDecisionResult,
  ApprovalItem,
  AuditResult,
  CallChain,
  CaseItem,
  DashboardSummary,
  EventItem,
  ExperimentDetail,
  ExperimentSummary,
  FindingsResult,
  Health,
  PolicyItem,
  Report,
  ScanResult,
} from './types'

// 跟随 Vite base：开发为 /api，生产挂在 /agent-security/api
const BASE = `${import.meta.env.BASE_URL.replace(/\/$/, '')}/api`

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...((init.headers as Record<string, string>) || {}),
    },
  })
  if (!response.ok) {
    let message = `请求失败（HTTP ${response.status}）`
    try {
      const data = await response.json()
      if (typeof data.detail === 'string') message = data.detail
      else if (data.detail) message = JSON.stringify(data.detail)
    } catch {
      // 保持默认错误信息
    }
    throw new Error(message)
  }
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

export const api = {
  health: () => request<Health>('/health'),

  dashboard: (agent?: string) =>
    request<DashboardSummary>(`/dashboard/summary${query({ agent })}`),

  agents: () => request<AgentSummary[]>('/agents'),
  agent: (publicId: string) => request<AgentDetail>(`/agents/${publicId}`),
  registerAgent: (payload: unknown) =>
    request<AgentDetail & { agent_token?: string }>('/agents', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  scan: (publicId: string) =>
    request<ScanResult>(`/agents/${publicId}/scan`, { method: 'POST' }),
  findings: (publicId: string) =>
    request<FindingsResult>(`/agents/${publicId}/findings`),

  policies: () => request<PolicyItem[]>('/policies'),
  activePolicy: (agent?: string) =>
    request<{ policy: PolicyItem | null }>(
      `/policies/active${agent ? `?agent=${encodeURIComponent(agent)}` : ''}`,
    ),
  draftFromFinding: (findingId: number) =>
    request<PolicyItem>(`/policies/draft-from-finding/${findingId}`, {
      method: 'POST',
    }),
  publishPolicy: (policyId: number) =>
    request<PolicyItem>(`/policies/${policyId}/publish`, { method: 'POST' }),

  events: (params: Record<string, string | number | undefined> = {}) =>
    request<EventItem[]>(`/events${query(params)}`),
  callChain: (callId: string) =>
    request<CallChain>(`/events/call/${encodeURIComponent(callId)}`),
  auditVerify: () => request<AuditResult>('/events/audit/verify'),
  eventDetail: (eventId: string) =>
    request<EventItem>(`/events/id/${encodeURIComponent(eventId)}`),

  approvals: (status?: string) =>
    request<ApprovalItem[]>(`/approvals${query({ status })}`),
  decideApproval: (approvalId: number, decision: 'approve' | 'deny' | 'tamper') =>
    request<ApprovalDecisionResult>(`/approvals/${approvalId}/decide`, {
      method: 'POST',
      body: JSON.stringify({ decision }),
    }),

  cases: () => request<CaseItem[]>('/redteam/cases'),
  runExperiment: (body: {
    case_key: string
    profile: 'unprotected' | 'protected'
    llm_mode?: string
    agent?: string
  }) =>
    request<ExperimentDetail>('/redteam/run', {
      method: 'POST',
      body: JSON.stringify({ ...body, llm_mode: body.llm_mode || 'mock' }),
    }),
  regression: (llmMode = 'mock', agent?: string) =>
    request<{ count: number; note: string; report: Report }>(
      '/redteam/regression',
      { method: 'POST', body: JSON.stringify({ llm_mode: llmMode, agent }) },
    ),
  report: (agent?: string) =>
    request<Report>(`/redteam/report${query({ agent })}`),
  experiments: (limit = 20, agent?: string) =>
    request<ExperimentSummary[]>(
      `/redteam/experiments${query({ limit, agent })}`,
    ),
  experiment: (experimentId: number) =>
    request<ExperimentDetail>(`/redteam/experiments/${experimentId}`),
}
