import type { components } from './schema'

export type EvaluationCreate = components['schemas']['EvaluationCreate']
export type EvaluationUpdate = components['schemas']['EvaluationUpdate']

// The backend returns plain dicts (no response_model), so OpenAPI has no response
// schemas; these mirror _detail() and list_evaluations() in routers/v1/evaluations.py.
export const PIPELINE_STATUSES = ['analysis', 'under_contract', 'closed', 'rejected'] as const
export type PipelineStatus = (typeof PIPELINE_STATUSES)[number]

export interface EvaluationSummary {
  id: string
  name: string
  address: string | null
  current_step: string
  complete: boolean
  updated_at: string | null
  revision: number
  archived?: boolean
  strategy?: string // ltr | flip | ...; a missing value reads as ltr
  status?: PipelineStatus // always sent by the server; a missing value reads as analysis
  lead_received_at?: string | null // set for webhook leads; never carries contact data
  lead_unread?: boolean // active lead not yet seen (Phase 5e)
  latest_analysis_at?: string | null // Phase 14: newest saved analysis (UTC, Z suffix); null when none
}
export interface EvaluationList {
  items: EvaluationSummary[]
  counts: { total: number; incomplete: number; by_status?: Record<PipelineStatus, number>; unread_leads?: number }
}
export interface EvaluationDetail {
  id: string
  name: string
  current_step: string
  revision: number
  strategy?: string // ltr | flip | wholesale | str | multifamily; a missing value reads as ltr
  status?: PipelineStatus
  archived?: boolean // set by the detail route (_detail); not in the OpenAPI schema
  inputs: Record<string, unknown>
  results: Record<string, unknown>
}

export interface ApiErrorDetail {
  field?: string
  message?: string
  type?: string
  // REVISION_CONFLICT (409)
  code?: string
  expected_revision?: number
  current_revision?: number
  [key: string]: unknown
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly detail: ApiErrorDetail[]

  constructor(status: number, code: string, message: string, detail: ApiErrorDetail[] = []) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.detail = detail
  }
}

const BASE = '/api/v1'

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${BASE}${path}`, {
      method,
      // FormData: the browser sets the multipart Content-Type (with boundary) itself.
      headers: body === undefined || body instanceof FormData ? { Accept: 'application/json' } : { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'NETWORK', 'Could not reach the server.')
  }

  if (response.status === 204) return undefined as T // DELETE routes with no body

  let payload: { success?: boolean; data?: T; error?: { code?: string; message?: string; detail?: ApiErrorDetail[] } | null } | null = null
  try {
    payload = await response.json()
  } catch {
    // Non-JSON body (proxy error page, empty 204, ...): handled below.
  }

  if (!response.ok) {
    const error = payload?.error
    throw new ApiError(
      response.status,
      error?.code ?? `HTTP_${response.status}`,
      error?.message ?? (response.statusText || 'Request failed.'),
      error?.detail ?? [],
    )
  }
  if (!payload || payload.success !== true) {
    throw new ApiError(response.status, 'INVALID_RESPONSE', 'The server returned an unexpected response.')
  }
  return payload.data as T
}

// The server default is archived=false, so the query is sent only for the archived view.
export const listEvaluations = (archived = false) =>
  request<EvaluationList>('GET', archived ? '/evaluations?archived=true' : '/evaluations')
// Phase 5e lead notifications; the count never carries contact data.
export const getLeadNotifications = () => request<{ unread: number }>('GET', '/evaluations/lead-notifications')
export const markLeadSeen = (id: string) =>
  request<{ seen_at: string }>('POST', `/evaluations/${encodeURIComponent(id)}/lead/seen`)
export const markAllLeadsSeen = () => request<{ marked: number; failed?: number }>('POST', '/evaluations/lead-notifications/seen-all')
export const archiveEvaluation = (id: string) =>
  request<EvaluationDetail>('POST', `/evaluations/${encodeURIComponent(id)}/archive`)
export const unarchiveEvaluation = (id: string) =>
  request<EvaluationDetail>('POST', `/evaluations/${encodeURIComponent(id)}/unarchive`)
// PATCH /evaluations/{id}/status; never changes revision (A1 D-A1-2).
export const setEvaluationStatus = (id: string, status: PipelineStatus, operationId: string) =>
  request<EvaluationDetail>('PATCH', `/evaluations/${encodeURIComponent(id)}/status`, {
    status,
    operation_id: operationId,
  })

// GET /evaluations/compare (read-only); the OpenAPI response is an untyped dict, so these mirror compare_evaluations().
export const COMPARE_METRICS = ['all_in_cost', 'equity_capture', 'monthly_cash_flow', 'cap_rate', 'dscr'] as const
export type CompareMetric = (typeof COMPARE_METRICS)[number]
export interface CompareRow {
  id: string
  name: string
  address: string | null
  archived: boolean
  complete: boolean
  metrics: Record<CompareMetric, number | null>
  rank: number | null
  status: 'ranked' | 'unknown'
}
export interface CompareResult {
  metric: CompareMetric
  direction: 'ascending' | 'descending'
  rows: CompareRow[]
  excluded: { id: string; reason: string }[]
}
export const compareEvaluations = (ids: string[], metric: CompareMetric) =>
  request<CompareResult>('GET', `/evaluations/compare?${ids.map((i) => `ids=${encodeURIComponent(i)}`).join('&')}&metric=${metric}`)

export type SensitivityInput = 'purchase_price' | 'monthly_rent' | 'interest_rate_pct' | 'vacancy_pct'
export type SensitivityMetric = 'monthly_cash_flow' | 'dscr' | 'cap_rate'
export interface SensitivityCell {
  row_index: number
  col_index: number
  step_label: string
  flexed_value: number | null
  value: number | null
  reason: 'invalid_input' | 'missing_input' | 'not_applicable' | 'incomplete' | null
  pass_state: 'pass' | 'fail' | 'unknown' | 'not_applicable' | 'none'
  rank: number | null
  is_base: boolean
}
export interface SensitivityResult {
  mode: 'one_way' | 'two_way'
  metric: SensitivityMetric | null
  metrics: SensitivityMetric[]
  base: { engine_version: string; values: Record<SensitivityMetric, number | null> }
  axes: { input: SensitivityInput; label: string; unit: 'percent' | 'points'; steps: { step: number; label: string }[] }[]
  cells: SensitivityCell[]
}
export const runSensitivity = (id: string, body: { axes: { input: SensitivityInput }[]; metric?: SensitivityMetric }) =>
  request<SensitivityResult>('POST', `/evaluations/${encodeURIComponent(id)}/sensitivity`, body)

// Phase 28 scenarios (REQ-2903, REQ-2904). Values are backend output; the frontend only formats them.
export type ScenarioOverrideName =
  | 'purchase_price' | 'monthly_rent' | 'interest_rate_pct' | 'vacancy_pct' | 'ltv_pct'
  | 'pmi_rate_pct' | 'points_pct' | 'heloc_amount' | 'heloc_rate_pct' | 'capex_reserve_pct'
export type ScenarioOverrides = Partial<Record<ScenarioOverrideName, number>>
export interface ScenarioRow { id: string; name: string; overrides: ScenarioOverrides; created_at: string; updated_at: string }
export const SCENARIO_METRICS = [
  'monthly_cash_flow', 'dscr', 'cap_rate', 'cash_on_cash_return', 'total_cash_required', 'pmi_monthly',
  'points_cost', 'heloc_monthly_interest', 'annual_debt_service_incl_extras',
] as const
export type ScenarioMetric = (typeof SCENARIO_METRICS)[number]
export interface ScenarioColumn {
  id?: string
  name?: string
  overrides?: ScenarioOverrides
  reason: 'invalid_input' | 'missing_input' | 'incomplete' | 'not_applicable' | null
  metrics: Record<ScenarioMetric, number | null>
  delta: Record<ScenarioMetric, number | null>
  pass_state: { monthly_cash_flow: string; dscr: string }
  extras_state: Record<string, 'set' | 'unknown' | 'not_applicable'>
}
export interface ScenarioCompare {
  engine_version: string
  base: ScenarioColumn
  scenarios: ScenarioColumn[]
  truncated: boolean
  total_scenarios: number
}
const scen = (id: string) => `/evaluations/${encodeURIComponent(id)}/scenarios`
export const listScenarios = (id: string) => request<{ items: ScenarioRow[] }>('GET', scen(id))
export const createScenario = (id: string, body: { name: string; overrides: ScenarioOverrides }) => request<ScenarioRow>('POST', scen(id), body)
export const patchScenario = (id: string, sid: string, body: { name?: string; overrides?: ScenarioOverrides }) =>
  request<ScenarioRow>('PATCH', `${scen(id)}/${encodeURIComponent(sid)}`, body)
export const deleteScenario = (id: string, sid: string) => request<{ deleted: boolean }>('DELETE', `${scen(id)}/${encodeURIComponent(sid)}`)
export const compareScenarios = (id: string, scenario_ids?: string[]) => request<ScenarioCompare>('POST', `${scen(id)}/compare`, scenario_ids ? { scenario_ids } : {})

// GET /deals/metrics/local returns an untyped dict keyed by UTC month ("YYYY-MM"); see
// DealRepository.local_metrics. "investors" is a per-installation flag, not a person count.
export interface LocalMonthMetrics {
  investors: number
  pursue: number
  pass: number
  investigate_further: number
  complete_decisions: number
  decisions_with_gaps: number
}
export const getLocalMetrics = () => request<Record<string, LocalMonthMetrics>>('GET', '/deals/metrics/local')

// POST /imports/crm-deals (multipart field "file"); report shape from crm_import_service.import_records.
export interface CrmImportReport {
  imported: { index: number; id?: string; name: string }[] // id absent in a dry run
  skipped: { index: number; reason: string; existing_id?: string }[]
  failed: { index: number; error: string }[]
  ignored_columns?: string[] // property CSV only
  dry_run?: true // present only on a preview
}
export const importCrmDeals = (file: File) => {
  const form = new FormData()
  form.append('file', file)
  return request<CrmImportReport>('POST', '/imports/crm-deals', form)
}
// POST /imports/property-csv; same report plus ignored_columns (property_csv_import_service).
export const importPropertyCsv = (file: File, opts: { dryRun?: boolean } = {}) => {
  const form = new FormData()
  form.append('file', file)
  return request<CrmImportReport>('POST', `/imports/property-csv${opts.dryRun ? '?dry_run=true' : ''}`, form)
}
// Provider settings and lookup preview (backend/app/routers/v1/providers.py); the key is never returned.
export interface ProviderState { configured: boolean; key_hint: string | null; consent: boolean; consent_updated_at: string | null }
export interface PropertyFactsData {
  formatted_address: string | null; property_type: string | null; bedrooms: number | null; bathrooms: number | null
  square_feet: number | null; year_built: number | null; lot_size: number | null
  latest_annual_property_tax: number | null; tax_year: number | null; source: string; retrieved_at: string
  asset_type_suggestion: string | null
}
// inputs.provider_sources entry (REQ-522); sent with the applied value, returned only while live.
export type ProviderSourceKey = 'sq_ft' | 'year_built' | 'asset_type' | 'monthly_rent' | 'annual_property_taxes' | 'arv'
export interface ProviderSource { provider: 'RentCast'; retrieved_at: string; value: number | string; range_low?: number | null; range_high?: number | null }
export interface EstimateData {
  estimate: number | null; range_low: number | null; range_high: number | null
  comparable_count: number | null; source: string; retrieved_at: string
}
export type LookupSection<T> = { status: 'available'; data: T } | { status: 'unavailable'; code: string; message: string }
export interface LookupResult { property: LookupSection<PropertyFactsData>; rent: LookupSection<EstimateData>; value: LookupSection<EstimateData> }
const RC = '/providers/rentcast'
export const getProviderState = () => request<ProviderState>('GET', RC)
export const saveProviderKey = (api_key: string) => request<ProviderState>('PUT', `${RC}/key`, { api_key })
export const removeProviderKey = () => request<ProviderState>('DELETE', `${RC}/key`)
export const setProviderConsent = (allowed: boolean) => request<ProviderState>('PUT', `${RC}/consent`, { allowed })
export const testProvider = () => request<{ ok: boolean; code: string | null }>('POST', `${RC}/test`)
export const lookupProvider = (address: string) => request<LookupResult>('POST', `${RC}/lookup`, { address })
// Phase 27: read-only market figures; the server labels every figure (kind, unit, period, source, as_of).
export interface MarketFigure {
  key: string
  label: string
  value: number | null
  unit: 'usd' | 'usd_per_month' | 'sqft' | 'count' | 'year'
  period: 'monthly' | 'annual' | 'point_in_time' | null
  range_low: number | null
  range_high: number | null
  as_of: string
  source: string
  kind: 'provider_estimate' | 'provider_record'
}
export interface MarketResult {
  address_used: string
  cached: boolean
  stale_reason: 'network' | 'timeout' | null
  as_of: string | null
  source: string
  figures: MarketFigure[]
  sections: { name: 'property' | 'rent' | 'value'; status: 'available' | 'unavailable'; code: string | null }[]
}
export const lookupMarket = (address: string, refresh = false) => request<MarketResult>('POST', '/market/lookup', { address, refresh })
export const createEvaluation = (body: EvaluationCreate) => request<EvaluationDetail>('POST', '/evaluations', body)
export interface StrategyInfo { name: string; label: string; enabled: boolean }
export const listStrategies = () => request<StrategyInfo[]>('GET', '/evaluations/strategies')
export const getEvaluation = (id: string) => request<EvaluationDetail>('GET', `/evaluations/${encodeURIComponent(id)}`)
export type QuickRequest = components['schemas']['QuickRequest']
export interface QuickAssumption { key: string; label: string; value: number; unit: string; source: 'suggestion' | 'user'; req: string }
// Mirrors compute_quick_results (the response is an untyped dict in OpenAPI).
export interface QuickResult {
  mode: 'QUICK'
  scope: 'QUICK'
  use_suggestions: boolean
  complete: boolean
  missing_fields: string[]
  deferred_fields: string[]
  verdict: { status: string; reasons: string[] }
  outputs: Record<string, number | null>
  output_states: Record<string, string>
  financing: Record<string, number | null>
  assumptions: QuickAssumption[]
  engine_version: string
}
// POST /evaluations/quick-analyze is stateless (REQ-1603): nothing is stored.
export const quickAnalyze = (body: QuickRequest) => request<QuickResult>('POST', '/evaluations/quick-analyze', body)
export const updateEvaluation = (id: string, body: EvaluationUpdate) =>
  request<EvaluationDetail>('PUT', `/evaluations/${encodeURIComponent(id)}`, body)
export const duplicateEvaluation = (id: string) =>
  request<EvaluationDetail>('POST', `/evaluations/${encodeURIComponent(id)}/duplicate`)

// Slice 2 decision loop (evaluation-scoped routes; backend/app/routers/v1/evaluations.py).
export interface MetricValue { state: string; value: number | null; unit: string; reasons: string[] }
export interface WarningItem { code: string; message: string; fields: string[] }
export interface DecisionSummary {
  id: string
  decision_type: 'pursue' | 'pass' | 'investigate_further'
  verdict_status: string
  revision: number
  created_at: string
  outdated: boolean
  snapshot_id?: string
  acknowledged_warnings?: string[]
  notes?: string | null
}
export interface DecisionReadiness {
  revision: number
  status: string
  reasons: string[]
  missing_fields: string[]
  missing_fields_by_step: Record<string, string[]>
  warnings: WarningItem[]
  decisions: Record<string, { allowed: boolean; blocked_by: string[] }>
  latest_decision: DecisionSummary | null
}
export interface AnalysisDetail {
  id: string
  origin: string
  revision: number
  created_at: string
  outdated: boolean
  payload: Record<string, unknown>
}
export interface HistoryItem {
  kind: 'analysis' | 'decision'
  id: string
  created_at: string
  revision: number
  outdated: boolean
  status: string
  decision_type?: DecisionSummary['decision_type']
}
export interface HistoryPage { items: HistoryItem[]; next_offset: number | null; current_revision: number }
export interface ActivityItem {
  id: string
  event_type: 'analysis_saved' | 'decision_recorded' | 'status_changed'
  created_at: string
  source_record_id: string | null
  old_status: string | null
  new_status: string | null
}
export interface ActivityPage { items: ActivityItem[]; next_offset: number | null }

export const saveAnalysis = (id: string, expectedRevision: number, operationId: string) =>
  request<AnalysisDetail>('POST', `/evaluations/${encodeURIComponent(id)}/analyses`, {
    expected_revision: expectedRevision,
    operation_id: operationId,
  })
export const getDecisionReadiness = (id: string) =>
  request<DecisionReadiness>('GET', `/evaluations/${encodeURIComponent(id)}/decision-readiness`)
export const recordDecision = (
  id: string,
  body: { decision_type: DecisionSummary['decision_type']; expected_revision: number; operation_id: string; notes?: string | null; acknowledged_warnings?: string[] },
) => request<DecisionSummary>('POST', `/evaluations/${encodeURIComponent(id)}/decisions`, body)
export const listHistory = (id: string, offset = 0) =>
  request<HistoryPage>('GET', `/evaluations/${encodeURIComponent(id)}/history?offset=${offset}`)
export const getAnalysis = (id: string, snapshotId: string) =>
  request<AnalysisDetail>('GET', `/evaluations/${encodeURIComponent(id)}/analyses/${encodeURIComponent(snapshotId)}`)
export const getDecision = (id: string, decisionId: string) =>
  request<DecisionSummary & { payload: Record<string, unknown> | null }>(
    'GET',
    `/evaluations/${encodeURIComponent(id)}/decisions/${encodeURIComponent(decisionId)}`,
  )
export const listActivity = (id: string, offset = 0) =>
  request<ActivityPage>('GET', `/evaluations/${encodeURIComponent(id)}/activity?offset=${offset}`)

// Phase 17 manual comps (backend/app/routers/v1/evaluations.py). Every number comes from the server (ADR-6).
export type CompCondition = 'poor' | 'fair' | 'average' | 'good' | 'renovated'
export interface CompAdjustment { label: string; amount: number }
export interface CompItem {
  id?: string | null
  address: string
  sale_price: number
  sq_ft: number
  sold_date: string
  distance_miles?: number | null
  condition?: CompCondition | null
  adjustments: CompAdjustment[]
  notes?: string | null
}
export interface CompsAccepted { arv: number; low: number; high: number; confidence: 'high' | 'medium' | 'low'; comp_count: number; accepted_at: string }
export interface CompsResult {
  comps: { id: string | null; adjusted_price: number; adjusted_ppsf: number; excluded: string | null }[]
  included_count: number
  arv_suggestion: number | null
  range_low: number | null
  range_high: number | null
  confidence: 'high' | 'medium' | 'low' | null
  spread_pct: number | null
  reason: string | null
}
export interface CompsResponse { items: CompItem[]; result: CompsResult; accepted: CompsAccepted | null }
export const getComps = (id: string) => request<CompsResponse>('GET', `/evaluations/${encodeURIComponent(id)}/comps`)
export const putComps = (id: string, items: CompItem[]) => request<CompsResponse>('PUT', `/evaluations/${encodeURIComponent(id)}/comps`, { items })
export const acceptComps = (id: string) => request<EvaluationDetail>('POST', `/evaluations/${encodeURIComponent(id)}/comps/accept`, {})

// Webhook lead intake (backend/app/routers/v1/webhooks.py); the secret is returned once, on generate.
export interface WebhookState { configured: boolean; key_hint: string | null; endpoint: string }
export interface LeadDetails { source: string; received_at: string; contact_name?: string; contact_phone?: string; notes?: string }
const WH = '/webhooks/lead-intake'
export const getWebhookState = () => request<WebhookState>('GET', WH)
export const generateWebhookSecret = () => request<WebhookState & { secret: string }>('POST', `${WH}/secret`)
export const deleteWebhookSecret = () => request<WebhookState>('DELETE', `${WH}/secret`)

// Phase 25: owner default criteria. null = unset (the built-in applies); 0 is a value.
export interface CriteriaDefaults {
  monthly_cash_flow_target: number | null
  dscr_target: number | null
  built_in: { monthly_cash_flow_target: number; dscr_target: number }
  updated_at: string | null
}
export const getCriteriaDefaults = () => request<CriteriaDefaults>('GET', '/deal-settings/criteria')
export const putCriteriaDefaults = (body: { monthly_cash_flow_target: number | null; dscr_target: number | null }) =>
  request<CriteriaDefaults>('PUT', '/deal-settings/criteria', body)

// Phase 24 estimated vs actual; mirrors routers/v1/actuals.py. Money is dollars with two decimals; the backend computes every figure.
export const ACTUAL_LINES = [
  'rent', 'other_income', 'property_taxes', 'insurance', 'hoa',
  'property_management', 'maintenance', 'utilities', 'other_expenses', 'debt_service',
] as const
export type ActualLine = (typeof ACTUAL_LINES)[number]
export interface ActualsRow {
  actual: number | null
  baseline: number | null
  variance: number | null
  variance_pct: number | null
  favorable: boolean | null
  complete?: boolean // totals only
}
export interface ActualsComparison {
  lines: Record<ActualLine, ActualsRow>
  totals: Record<'total_income' | 'total_expenses' | 'noi' | 'cash_flow', ActualsRow>
}
export interface ActualsMonth {
  period: string
  lines: Record<ActualLine, number | null>
  comparison: ActualsComparison
  updated_at: string | null
}
export interface ActualsPayload {
  revision: number
  baseline: { snapshot_id: string; assessment_revision: number; created_at: string | null; newer_available: boolean } | null
  months: ActualsMonth[]
  ytd: (ActualsComparison & { year: number; months_recorded: number })[]
  can_record: boolean
  strategy_supported: boolean
  archived: boolean
}
const actualsPath = (id: string) => `/evaluations/${encodeURIComponent(id)}/actuals`
export const getActuals = (id: string) => request<ActualsPayload>('GET', actualsPath(id))
// Lines go as typed text (blank is null) so the backend parses the exact decimal.
export const putActualMonth = (id: string, period: string, expectedRevision: number, lines: Partial<Record<ActualLine, string | null>>) =>
  request<{ revision: number; month: ActualsMonth }>('PUT', `${actualsPath(id)}/${encodeURIComponent(period)}`, { expected_revision: expectedRevision, ...lines })
export const deleteActualMonth = (id: string, period: string, expectedRevision: number) =>
  request<ActualsPayload>('DELETE', `${actualsPath(id)}/${encodeURIComponent(period)}?expected_revision=${expectedRevision}`)
export const rebaselineActuals = (id: string, expectedRevision: number) =>
  request<ActualsPayload>('POST', `${actualsPath(id)}/rebaseline`, { expected_revision: expectedRevision })

// Phase 26 follow-up tasks and Inbox (backend/app/routers/v1/tasks.py). Plain dicts, so no OpenAPI response schemas.
export interface DealTask {
  id: string
  deal_id: string
  title: string
  due_on: string | null // YYYY-MM-DD calendar date; parse with taskDates.parseLocalDate
  status: 'open' | 'done'
  snoozed_until: string | null // UTC, Z suffix
  completed_at: string | null
  created_at: string | null
  updated_at: string | null
}
export interface InboxTask { id: string; title: string; due_on: string | null; deal_id: string; deal_label: string; snoozed_until: string | null }
export interface Inbox { overdue: InboxTask[]; due_today: InboxTask[]; upcoming: InboxTask[]; snoozed: InboxTask[]; leads: { unread: number } }
const dealTasks = (dealId: string) => `/deals/${encodeURIComponent(dealId)}/tasks`
const task = (id: string) => `/tasks/${encodeURIComponent(id)}`
export const listDealTasks = (dealId: string) => request<{ items: DealTask[] }>('GET', dealTasks(dealId))
export const createDealTask = (dealId: string, body: { title: string; due_on?: string | null }) => request<DealTask>('POST', dealTasks(dealId), body)
export const updateTask = (id: string, body: { title?: string; due_on?: string | null }) => request<DealTask>('PATCH', task(id), body)
export const completeTask = (id: string) => request<DealTask>('POST', `${task(id)}/complete`)
export const reopenTask = (id: string) => request<DealTask>('POST', `${task(id)}/reopen`)
export const snoozeTask = (id: string, until: string) => request<DealTask>('POST', `${task(id)}/snooze`, { until })
export const unsnoozeTask = (id: string) => request<DealTask>('DELETE', `${task(id)}/snooze`)
export const deleteTask = (id: string) => request<{ deleted: boolean }>('DELETE', task(id))
export const getInbox = (today: string) => request<Inbox>('GET', `/inbox?today=${encodeURIComponent(today)}`)
// Phase 29 attachments and inspection (backend/app/routers/v1/attachments.py). The server sends effective_alt_text; the UI never builds it.
export interface Attachment {
  id: string
  deal_id: string
  original_name: string
  content_type: 'image/jpeg' | 'image/png' | 'application/pdf'
  kind: 'photo' | 'document'
  size_bytes: number
  caption: string | null
  alt_text: string | null
  effective_alt_text: string
  orientation: number | null
  metadata_stripped: boolean
  created_at: string
}
export type InspectionState = 'pass' | 'fail' | 'unknown'
export interface InspectionItem {
  id: string
  group_name: string
  label: string
  position: number
  state: InspectionState
  note: string | null
  attachment_ids: string[]
  is_custom: boolean
}
export interface Inspection {
  id: string
  deal_id: string
  template_version: string
  summary: Record<InspectionState, number>
  items: InspectionItem[]
}
const dealPath = (id: string) => `/deals/${encodeURIComponent(id)}`
export const listAttachments = (id: string) => request<Attachment[]>('GET', `${dealPath(id)}/attachments`)
export const uploadAttachment = (id: string, file: File) => {
  const form = new FormData()
  form.append('file', file)
  return request<Attachment>('POST', `${dealPath(id)}/attachments`, form)
}
export const patchAttachment = (id: string, attachmentId: string, body: { caption?: string | null; alt_text?: string | null }) =>
  request<Attachment>('PATCH', `${dealPath(id)}/attachments/${encodeURIComponent(attachmentId)}`, body)
export const deleteAttachment = (id: string, attachmentId: string) =>
  request<void>('DELETE', `${dealPath(id)}/attachments/${encodeURIComponent(attachmentId)}`)
export const deleteDealFiles = (id: string) => request<void>('DELETE', `${dealPath(id)}/attachments`)
/** Raw bytes for an object URL; <img src> cannot carry a credential header (D10). Throws ApiError with the server code. */
export async function fetchAttachmentBlob(id: string, attachmentId: string): Promise<Blob> {
  let response: Response
  try {
    response = await fetch(`${BASE}${dealPath(id)}/attachments/${encodeURIComponent(attachmentId)}/file`)
  } catch {
    throw new ApiError(0, 'NETWORK', 'Could not reach the server.')
  }
  if (!response.ok) {
    let error: { code?: string; message?: string } | null | undefined
    try {
      error = (await response.json()).error
    } catch {
      // not JSON
    }
    throw new ApiError(response.status, error?.code ?? `HTTP_${response.status}`, error?.message ?? 'Request failed.')
  }
  return response.blob()
}
export const getInspection = (id: string) => request<Inspection>('GET', `${dealPath(id)}/inspection`)
export const createInspection = (id: string) => request<Inspection>('POST', `${dealPath(id)}/inspection`)
export const deleteInspection = (id: string) => request<void>('DELETE', `${dealPath(id)}/inspection`)
export const patchInspectionItem = (id: string, itemId: string, body: { state?: InspectionState; note?: string | null; attachment_ids?: string[] }) =>
  request<Inspection>('PATCH', `${dealPath(id)}/inspection/items/${encodeURIComponent(itemId)}`, body)
export const addInspectionItem = (id: string, label: string) => request<Inspection>('POST', `${dealPath(id)}/inspection/items`, { label })
export const deleteInspectionItem = (id: string, itemId: string) =>
  request<void>('DELETE', `${dealPath(id)}/inspection/items/${encodeURIComponent(itemId)}`)

// Phase 31 properties, units and listings (backend/app/routers/v1/properties.py). Plain dicts, so no OpenAPI response schemas.
export type UnitStatus = 'vacant' | 'listed' | 'leased' | 'offline'
export type ListingEndReason = 'rented' | 'withdrawn' | 'expired'
export interface Unit {
  id: string
  property_id: string
  label: string
  beds: number | null
  baths: number | null
  sq_ft: number | null
  status: UnitStatus
  target_rent: number | null // dollars per month
  notes: string | null
  archived: boolean
  created_at: string | null
  updated_at: string | null
}
export interface Property {
  id: string
  deal_id: string | null
  name: string
  address: string
  property_type: string | null
  notes: string | null
  archived: boolean
  created_at: string | null
  updated_at: string | null
  units?: Unit[] // present on get and convert only
}
export interface ListingRentChange { asking_rent: number; changed_on: string }
export interface Listing {
  id: string
  unit_id: string
  asking_rent: number // dollars per month; an owner-entered value, not an estimate
  available_on: string // YYYY-MM-DD
  channels: string[]
  description: string | null
  status: 'active' | 'ended'
  started_on: string
  ended_on: string | null
  end_reason: ListingEndReason | null
  days_on_market: number
  rent_changes: ListingRentChange[]
}
export type PropertyInput = { name: string; address: string; property_type?: string | null; notes?: string | null }
export type UnitInput = { label?: string; beds?: number | null; baths?: number | null; sq_ft?: number | null; target_rent?: number | null; notes?: string | null }
export type ListingInput = { asking_rent: number; available_on: string; channels: string[]; description: string | null }
const property = (id: string) => `/properties/${encodeURIComponent(id)}`
const unit = (id: string) => `/units/${encodeURIComponent(id)}`
const listing = (id: string) => `/listings/${encodeURIComponent(id)}`
export const listProperties = (q: { archived?: boolean; offset?: number; limit?: number } = {}) => {
  const params = new URLSearchParams()
  if (q.archived !== undefined) params.set('archived', String(q.archived))
  if (q.offset !== undefined) params.set('offset', String(q.offset))
  if (q.limit !== undefined) params.set('limit', String(q.limit))
  const qs = params.toString()
  return request<{ items: Property[]; total: number }>('GET', `/properties${qs ? `?${qs}` : ''}`)
}
export const getProperty = (id: string) => request<Property & { units: Unit[] }>('GET', property(id))
export const createProperty = (body: PropertyInput) => request<Property>('POST', '/properties', body)
export const updateProperty = (id: string, body: Partial<PropertyInput>) => request<Property>('PATCH', property(id), body)
export const archiveProperty = (id: string) => request<Property>('POST', `${property(id)}/archive`)
export const restoreProperty = (id: string) => request<Property>('POST', `${property(id)}/restore`)
export const createUnit = (propertyId: string, body: UnitInput & { label: string }) => request<Unit>('POST', `${property(propertyId)}/units`, body)
export const updateUnit = (id: string, body: UnitInput) => request<Unit>('PATCH', unit(id), body)
export const archiveUnit = (id: string) => request<Unit>('POST', `${unit(id)}/archive`)
export const setUnitStatus = (id: string, status: UnitStatus) => request<Unit>('POST', `${unit(id)}/status`, { status })
export const listUnitListings = (unitId: string) => request<{ items: Listing[] }>('GET', `${unit(unitId)}/listings`)
export const createListing = (unitId: string, body: ListingInput) => request<Listing>('POST', `${unit(unitId)}/listings`, body)
export const updateListing = (id: string, body: Partial<ListingInput>) => request<Listing>('PATCH', listing(id), body)
export const endListing = (id: string, reason: ListingEndReason) => request<Listing>('POST', `${listing(id)}/end`, { reason })
export const convertDealToProperty = (dealId: string) => request<Property & { units: Unit[] }>('POST', `/evaluations/${encodeURIComponent(dealId)}/convert-to-property`)

// Phase 32 leasing (backend/app/routers/v1/leases.py). Plain dicts, so no OpenAPI response schemas.
export type LeaseEndReason = 'completed' | 'terminated'
export interface LeaseRentChange { old_rent: number; new_rent: number; changed_on: string }
export interface Lease {
  id: string
  unit_id: string
  tenant_name: string
  tenant_email: string | null
  tenant_phone: string | null
  start_on: string // YYYY-MM-DD
  end_on: string | null
  month_to_month: boolean
  monthly_rent: number // dollars per month
  security_deposit: number // one-time dollars
  status: 'active' | 'ended'
  ended_on: string | null
  end_reason: LeaseEndReason | null
  notes: string | null
  days_remaining: number | null
  rent_changes: LeaseRentChange[]
  created_at: string | null
}
export type LeaseInput = {
  tenant_name: string
  tenant_email?: string | null
  tenant_phone?: string | null
  start_on: string
  end_on?: string | null
  month_to_month?: boolean
  monthly_rent: number
  security_deposit?: number
  notes?: string | null
}
const lease = (id: string) => `/leases/${encodeURIComponent(id)}`
export const listUnitLeases = (unitId: string) => request<{ items: Lease[] }>('GET', `${unit(unitId)}/leases`)
export const createLease = (unitId: string, body: LeaseInput) => request<Lease>('POST', `${unit(unitId)}/leases`, body)
export const updateLease = (id: string, body: Partial<LeaseInput>) => request<Lease>('PATCH', lease(id), body)
export const endLease = (id: string, reason: LeaseEndReason) => request<Lease>('POST', `${lease(id)}/end`, { reason })

// Phase 35 leasing hub (backend/app/routers/v1/leases.py).
export interface HubLease extends Lease {
  unit: { id: string; name: string }
  property: { id: string; name: string; address: string | null; archived: boolean }
}
export interface LeasesSummary {
  active: number
  month_to_month: number
  expiring_30: number
  expiring_60: number
  expiring_90: number
  expired_active: number
  vacant_units: number
  monthly_rent_total: number // USD per month
  deposits_held_total: number // USD one-time
}
export interface LeaseListParams { status?: 'active' | 'ended' | 'all'; expiring_within?: 30 | 60 | 90; q?: string; limit?: number; offset?: number }
export const getLeasesSummary = () => request<LeasesSummary>('GET', '/leases/summary')
export const listLeases = (p: LeaseListParams = {}) => {
  const qs = new URLSearchParams()
  for (const [k, v] of Object.entries(p)) if (v !== undefined && v !== '') qs.set(k, String(v))
  const s = qs.toString()
  return request<{ items: HubLease[]; total: number; limit: number; offset: number }>('GET', `/leases${s ? `?${s}` : ''}`)
}
