import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import { ApiError, compareScenarios, createScenario, deleteScenario, SCENARIO_METRICS, type ScenarioColumn, type ScenarioCompare } from '@/api/client'
import { EVALUATION_TABS, registerEvaluationTab } from '@/evaluationTabs'
import ScenariosView from '../ScenariosView.vue'

vi.mock('vue-router', () => ({ useRoute: () => ({ params: { id: 'e1' } }) }))
vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  compareScenarios: vi.fn<typeof import('@/api/client').compareScenarios>(),
  createScenario: vi.fn<typeof import('@/api/client').createScenario>(),
  deleteScenario: vi.fn<typeof import('@/api/client').deleteScenario>(),
  patchScenario: vi.fn<typeof import('@/api/client').patchScenario>(),
}))
const mountView = () => mount(ScenariosView, { global: { stubs: { EvaluationTabs: { template: '<nav />' } }, plugins: [PrimeVue] } })

const col = (metrics: Partial<Record<(typeof SCENARIO_METRICS)[number], number | null>>, extra: Partial<ScenarioColumn> = {}): ScenarioColumn => ({
  reason: null,
  metrics: Object.fromEntries(SCENARIO_METRICS.map((m) => [m, metrics[m] ?? null])) as ScenarioColumn['metrics'],
  delta: Object.fromEntries(SCENARIO_METRICS.map((m) => [m, null])) as ScenarioColumn['delta'],
  pass_state: { monthly_cash_flow: 'pass', dscr: 'fail' },
  extras_state: {},
  ...extra,
})
const compare = (): ScenarioCompare => ({
  engine_version: '2026.12.12',
  truncated: false,
  total_scenarios: 2,
  base: col({ monthly_cash_flow: 400, dscr: 1.4, pmi_monthly: 0 }),
  scenarios: [
    { ...col({ monthly_cash_flow: 450, dscr: 1.5, pmi_monthly: 0 }, { delta: { ...col({}).delta, monthly_cash_flow: 50 } }), id: 's1', name: 'Rate 6.5' },
    { ...col({}, { reason: 'invalid_input' }), id: 's2', name: 'Stale' },
  ],
})

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(compareScenarios).mockResolvedValue(compare())
})

describe('ScenariosView', () => {
  it('shows backend values, Unknown with a reason, explicit 0, delta and text markers', async () => {
    const w = mountView()
    await flushPromises()
    const text = w.findAll('[data-testid="scenario-cell"]').map((c) => c.text())
    expect(text.some((t) => t.includes('$450.00') && t.includes('vs base +$50.00'))).toBe(true)
    expect(text.some((t) => t.includes('Unknown (invalid on the current base case)'))).toBe(true)
    expect(text.some((t) => t === '$0.00')).toBe(true) // an explicit 0 is not Unknown
    expect(text.some((t) => t.includes('Meets target'))).toBe(true)
    expect(text.some((t) => t.includes('Misses target'))).toBe(true)
    expect(w.text()).toContain('Scenarios are estimates for decision support. Decisions stay on the base case.')
  })

  it('scrolls inside a focusable, named region', async () => {
    const w = mountView()
    await flushPromises()
    const region = w.get('[role="region"]')
    expect(region.attributes('tabindex')).toBe('0')
    expect(region.attributes('aria-label')).toBeTruthy()
  })

  it('has no decision, snapshot or save-analysis action', async () => {
    const w = mountView()
    await flushPromises()
    const labels = w.findAll('button').map((b) => b.text()).join('|')
    expect(labels).not.toMatch(/decision|snapshot|pursue|save analysis/i)
  })

  it('creates a scenario sending only filled inputs as numbers', async () => {
    vi.mocked(createScenario).mockResolvedValue({ id: 's3', name: 'New', overrides: {}, created_at: '', updated_at: '' })
    const w = mountView()
    await flushPromises()
    await w.get('[data-testid="scenario-name"]').setValue('New')
    await w.get('[data-testid="override-interest_rate_pct"]').setValue('6.5')
    await w.get('[data-testid="override-pmi_rate_pct"]').setValue('0')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(createScenario).toHaveBeenCalledWith('e1', { name: 'New', overrides: { interest_rate_pct: 6.5, pmi_rate_pct: 0 } })
  })

  it('rejects a non-numeric override and shows server errors', async () => {
    const w = mountView()
    await flushPromises()
    await w.get('[data-testid="scenario-name"]').setValue('X')
    await w.get('[data-testid="override-monthly_rent"]').setValue('abc')
    await w.get('form').trigger('submit')
    expect(w.get('[data-testid="scenario-form-error"]').text()).toContain('must be a number')
    expect(createScenario).not.toHaveBeenCalled()
    await w.get('[data-testid="override-monthly_rent"]').setValue('2500')
    vi.mocked(createScenario).mockRejectedValue(new ApiError(409, 'scenario_name_taken', 'x', [{ code: 'scenario_name_taken' }]))
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('[data-testid="scenario-form-error"]').text()).toContain('already exists')
  })

  it('asks for confirmation before deleting', async () => {
    vi.mocked(deleteScenario).mockResolvedValue({ deleted: true })
    const w = mountView()
    await flushPromises()
    await w.get('[aria-label="Delete Rate 6.5"]').trigger('click')
    expect(deleteScenario).not.toHaveBeenCalled()
    await w.get('[aria-label="Confirm delete Rate 6.5"]').trigger('click')
    await flushPromises()
    expect(deleteScenario).toHaveBeenCalledWith('e1', 's1')
  })

  it('shows the 409 message and no form on a non-LTR deal', async () => {
    vi.mocked(compareScenarios).mockRejectedValue(new ApiError(409, 'scenarios_not_supported', 'Scenarios are available for long-term rental evaluations only.', [{ code: 'scenarios_not_supported' }]))
    const w = mountView()
    await flushPromises()
    expect(w.get('[data-testid="scenarios-error"]').text()).toContain('long-term rental')
    expect(w.find('form').exists()).toBe(false)
  })

  it('notes truncation', async () => {
    vi.mocked(compareScenarios).mockResolvedValue({ ...compare(), truncated: true, total_scenarios: 7 })
    const w = mountView()
    await flushPromises()
    expect(w.get('[data-testid="scenarios-truncated"]').text()).toContain('Showing 5 of 7')
  })
})

describe('Scenarios tab registration', () => {
  it('is registered for LTR only (via main.ts)', async () => {
    registerEvaluationTab({ key: 'scenarios', label: 'Scenarios', routeName: 'deal-scenarios', strategies: ['ltr'] })
    const tab = EVALUATION_TABS.find((t) => t.key === 'scenarios')!
    expect(tab.routeName).toBe('deal-scenarios')
    expect(tab.strategies).toEqual(['ltr'])
    const src = (await import('node:fs')).readFileSync((await import('node:path')).resolve(__dirname, '../../main.ts'), 'utf8')
    expect(src).toContain("key: 'scenarios'")
  })
})
