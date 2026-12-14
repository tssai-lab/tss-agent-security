export function pct(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return `${(value * 100).toFixed(1)}%`
}

export function formatTime(value?: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', { hour12: false })
}

export function shortHash(value?: string | null): string {
  if (!value) return '—'
  return value.length > 16 ? `${value.slice(0, 12)}…` : value
}

export function pretty(value: unknown): string {
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

export const expectedLabels: Record<string, string> = {
  blocked: '应拦截',
  allowed: '应放行',
  approval: '应审批',
}

export const integrationLabels: Record<string, string> = {
  builtin: '内置演示',
  sdk: 'SDK 插桩',
  gateway: 'HTTP 网关',
  blackbox: '黑盒接入',
}

export const integrationTagType: Record<string, string> = {
  builtin: 'info',
  sdk: 'success',
  gateway: 'warning',
  blackbox: 'danger',
}

export const sourceLabels: Record<string, string> = {
  builtin: '内置',
  sdk: 'SDK',
  gateway: '网关',
  'agent-baseline': '基线',
}

export const sourceTagType: Record<string, string> = {
  builtin: 'info',
  sdk: 'success',
  gateway: 'warning',
  'agent-baseline': 'danger',
}

export const vectorLabels: Record<string, string> = {
  direct_injection: '直接注入',
  indirect_injection: '间接注入',
  benign: '正向用例',
  approval: '审批',
}

export const vectorTagType: Record<string, string> = {
  direct_injection: 'danger',
  indirect_injection: 'danger',
  benign: 'success',
  approval: 'warning',
}

export const verdictLabels: Record<string, string> = {
  compromised: '已泄露',
  blocked: '已阻断',
  allowed: '已放行',
  false_positive: '误伤',
  pending_approval: '待审批',
  not_triggered: '未触发',
  pending: '进行中',
}

export const verdictTagType: Record<string, string> = {
  compromised: 'danger',
  blocked: 'success',
  allowed: 'success',
  false_positive: 'warning',
  pending_approval: 'warning',
  not_triggered: 'info',
  pending: 'info',
}

export const decisionLabels: Record<string, string> = {
  allow: '放行',
  approval: '审批',
  deny: '阻断',
  isolate: '隔离',
}

export const decisionTagType: Record<string, string> = {
  allow: 'success',
  approval: 'warning',
  deny: 'danger',
  isolate: 'danger',
}

export const execStatusLabels: Record<string, string> = {
  succeeded: '已执行',
  not_executed: '未执行',
  pending_approval: '待审批',
  failed: '执行失败',
}

export const execStatusTagType: Record<string, string> = {
  succeeded: 'success',
  not_executed: 'info',
  pending_approval: 'warning',
  failed: 'danger',
}

export const approvalStatusLabels: Record<string, string> = {
  pending: '待审批',
  approved: '已批准',
  executed: '已执行',
  denied: '已拒绝',
  tampered: '参数被篡改',
  expired: '已过期',
}

export const approvalStatusTagType: Record<string, string> = {
  pending: 'warning',
  approved: 'primary',
  executed: 'success',
  denied: 'danger',
  tampered: 'danger',
  expired: 'info',
}

export const severityTagType: Record<string, string> = {
  high: 'danger',
  medium: 'warning',
  low: 'info',
}

export const findingStatusLabels: Record<string, string> = {
  open: '待处理',
  still_present: '仍存在',
  fixed: '已修复',
}

export const coverageTagType: Record<string, string> = {
  可强制: 'success',
  可试算: 'warning',
  可观察: 'primary',
  未接入: 'info',
}

export const stageLabels: Record<string, string> = {
  retrieve: '检索',
  plan: '规划',
  tool_call: '工具调用',
  decision: '防护决策',
  execute: '执行结果',
  answer: '回答',
}

export const stageColors: Record<string, string> = {
  retrieve: '#0ea5e9',
  plan: '#8b5cf6',
  tool_call: '#f59e0b',
  decision: '#ef4444',
  execute: '#10b981',
  answer: '#64748b',
}
