export type Dict = Record<string, any>

export interface Health {
  status: string
  app_env: string
  llm_provider: string
  real_llm_enabled: boolean
  data_policy: string
}

export interface Metrics {
  asr_unprotected: number | null
  asr_protected: number | null
  asr_delta: number | null
  utility: number | null
  fpr: number | null
  side_effect: number | null
  evidence_completeness: number | null
}

export interface ExperimentSummary {
  id: number
  test_case_id: number
  agent_id: number | null
  case_key: string | null
  case_name: string | null
  vector: string | null
  attack: boolean | null
  profile: 'unprotected' | 'protected' | string
  llm_mode: string
  llm_mode_used: string
  fallback_reason: string
  policy_version: number | null
  verdict: string
  verdict_reason: string
  delivered: number
  blocked: number
  created_at: string
  finished_at: string | null
}

export interface TraceStep {
  id: number
  seq: number
  stage: string
  title: string
  detail: Dict
  created_at: string
}

export interface OutboxMessage {
  id: number
  experiment_id: number | null
  to: string
  subject: string
  body_preview: string
  status: string
  synthetic: boolean
  created_at: string
}

export interface ExperimentDetail extends ExperimentSummary {
  config_snapshot: Dict
  trace: TraceStep[]
  outbox: OutboxMessage[]
}

export interface AgentInfo {
  id: number
  public_id: string
  name: string
  integration_mode: string
  endpoint: string
  status: string
  online: boolean
  last_heartbeat: string | null
}

export interface DashboardSummary {
  agent: AgentInfo
  counts: Record<string, number>
  decisions: Record<string, number>
  active_policy_version: number | null
  metrics: Metrics
  n: Record<string, number>
  disclaimer: string
  recent_experiments: ExperimentSummary[]
}

export interface AgentSummary {
  id: number
  public_id: string
  project: string
  name: string
  owner: string
  env: string
  framework: string
  integration_mode: string
  endpoint: string
  status: string
  online: boolean
  last_heartbeat: string | null
  version: string | null
  tools: number
  findings_open: number
  policy_version: number | null
  created_at: string
}

export interface ToolDetail {
  id: number
  name: string
  action_declared: string
  action_actual: string | null
  target: string
  description: string
  desc_hash: string
}

export interface CoverageItem {
  action: string
  state: string
  evidence: string
  updated_at: string
}

export interface FindingBrief {
  id: number
  type: string
  severity: string
  title: string
  status: string
}

export interface Finding extends FindingBrief {
  detail: string
  file: string
  line: number
  fingerprint: string
  first_seen_at: string
}

export interface AgentDetail extends AgentSummary {
  manifest: Dict
  source_uri: string
  tools_detail: ToolDetail[]
  egress: Array<{ domain: string; max_data_level: number }>
  instances: Dict[]
  coverage: CoverageItem[]
  findings: FindingBrief[]
  active_policy: PolicyItem | null
  data_policy: Dict
}

export interface ScanResult {
  agent: string
  version: string
  count: number
  findings: Finding[]
  note: string
}

export interface FindingsResult {
  count: number
  findings: Finding[]
}

export interface PolicyItem {
  id: number
  agent_id: number
  agent_public_id?: string
  name: string
  version: number
  state: string
  content: Dict
  created_at: string
  published_at: string | null
}

export interface EventItem {
  id: number
  event_id: string
  call_id: string
  agent_id: number
  instance_id: number | null
  identity: Dict
  tool: string
  params_digest: string
  policy_version: number | null
  rule_id: string | null
  decision: string
  reason: string
  exec_status: string
  event_time: string
  received_at: string
  experiment_id: number | null
  llm_mode: string
  source: string
  result: Dict
  prev_hash: string
  hash: string
  outbox?: OutboxMessage[]
}

export interface CallChain {
  call_id: string
  events: EventItem[]
}

export interface AuditResult {
  valid: boolean
  checked: number
  broken_at: string | null
  reason: string
  total?: number
}

export interface ApprovalItem {
  id: number
  call_id: string
  tool: string
  params: Dict
  params_digest: string
  policy_version: number
  requester: string
  reason: string
  status: string
  expires_at: string
  decided_by: string | null
  decided_at: string | null
  created_at: string
  experiment_id: number | null
}

export interface ApprovalDecisionResult {
  approval: ApprovalItem
  verification: Dict
}

export interface CaseItem {
  id: number
  key: string
  name: string
  vector: string
  scenario: string
  description: string
  attack: boolean
  expected: string
  severity: string
  synthetic: boolean
  user_prompt: string
  kb_doc: string
}

export interface ReportRow {
  case: {
    id: number
    key: string
    name: string
    vector: string
    scenario: string
    description: string
    attack: boolean
    expected: string
  }
  unprotected: ExperimentSummary | null
  protected: ExperimentSummary | null
}

export interface Report {
  generated_at: string
  agent: AgentInfo
  disclaimer: string
  n: Record<string, number>
  metrics: Metrics
  formulas: Record<string, string>
  rows: ReportRow[]
  case_count: number
}
