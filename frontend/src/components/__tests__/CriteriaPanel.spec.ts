import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createPinia, setActivePinia } from 'pinia'

import type { EvaluationDetail } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'
import CriteriaPanel from '../CriteriaPanel.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
}))
import { updateEvaluation } from '@/api/client'
const update = vi.mocked(updateEvaluation)

const results = (over: Record<string, unknown> = {}, rs?: unknown[]) => ({
  criteria: { monthly_cash_flow_target: 300, dscr_target: 1.2, monthly_cash_flow_target_is_default: true, dscr_target_is_default: true, monthly_cash_flow_target_source: 'built_in', dscr_target_source: 'built_in', ...over },
  criteria_results: rs ?? [
    { criterion: 'monthly_cash_flow', target: 300, status: 'met', reason: 'Monthly cash flow meets the $300 target.' },
    { criterion: 'dscr', target: 1.2, status: 'not_met', reason: 'DSCR is below the 1.20 target.' },
  ],
})
const detail = (r: Record<string, unknown>): EvaluationDetail => ({ id: 'e1', name: 'Oak', current_step: 'analysis', revision: 1, inputs: {}, results: r })

function mountWith(r: Record<string, unknown>) {
  const store = useEvaluationStore()
  store.load(detail(r))
  update.mockImplementation(async (_id, body) => ({ ...detail(r), revision: body.expected_revision + 1 }))
  return { w: mount(CriteriaPanel, { global: { plugins: [PrimeVue] } }), store }
}
const sentCriteria = () => update.mock.calls.map((c) => (c[1].inputs as { criteria?: unknown }).criteria)

beforeEach(() => {
  setActivePinia(createPinia())
  update.mockReset()
})

describe('CriteriaPanel', () => {
  it('shows defaults as flagged suggestions and sends nothing when untouched', async () => {
    const { w } = mountWith(results())
    expect(w.get('[data-testid="source-monthly_cash_flow"]').text()).toBe('Built-in: $300.00')
    expect(w.get('[data-testid="source-dscr"]').text()).toBe('Built-in: 1.20x')
    await w.get('#crit-dscr').trigger('blur')
    await flushPromises()
    expect(update).not.toHaveBeenCalled()
  })

  it('Use suggested value sends that one target', async () => {
    const { w } = mountWith(results())
    await w.get('[data-testid="use-suggested-dscr"]').trigger('click')
    await flushPromises()
    expect(sentCriteria()).toEqual([{ dscr_target: 1.2 }])
  })

  it('an explicit 0 is entered and sent', async () => {
    const { w } = mountWith(results())
    await w.get('#crit-monthly_cash_flow').setValue('0')
    await w.get('#crit-monthly_cash_flow').trigger('blur')
    await flushPromises()
    expect(sentCriteria()).toEqual([{ monthly_cash_flow_target: 0 }])
  })

  it('invalid values show an error and send nothing', async () => {
    const { w } = mountWith(results())
    await w.get('#crit-dscr').setValue('-1')
    await w.get('#crit-dscr').trigger('blur')
    await flushPromises()
    expect(w.text()).toContain('Enter a value from 0 to 100.')
    expect(w.get('#crit-dscr').classes()).toContain('p-invalid')
    expect(update).not.toHaveBeenCalled()
  })

  it('a stored target shows a reset control that sends null', async () => {
    const { w } = mountWith(results({ dscr_target: 1.5, dscr_target_is_default: false, dscr_target_source: 'deal' }))
    expect((w.get('#crit-dscr').element as HTMLInputElement).value).toBe('1.5')
    expect(w.find('[data-testid="use-suggested-dscr"]').exists()).toBe(false)
    await w.get('[data-testid="reset-dscr"]').trigger('click')
    await flushPromises()
    expect(sentCriteria()).toEqual([{ dscr_target: null }])
  })

  it('renders four distinct status labels with reasons', () => {
    const rs = [
      { criterion: 'monthly_cash_flow', target: 300, status: 'cannot_evaluate', reason: 'Monthly cash flow is unavailable, so the target cannot be checked.' },
      { criterion: 'dscr', target: 1.2, status: 'met', reason: 'DSCR meets the 1.20 target.' },
    ]
    const { w } = mountWith(results({}, rs))
    expect(w.get('[data-testid="status-monthly_cash_flow"]').text()).toContain('Cannot evaluate')
    expect(w.get('[data-testid="status-monthly_cash_flow"]').text()).toContain('cannot be checked')
    expect(w.get('[data-testid="status-dscr"]').text()).toContain('Met')
    const label = (status: string) => {
      const m = mountWith(results({}, [{ criterion: 'dscr', target: 1.2, status, reason: 'r' }, { criterion: 'monthly_cash_flow', target: 300, status: 'met', reason: 'r' }]))
      return m.w.get('[data-testid="status-dscr"]').text()
    }
    const texts = ['met', 'not_met', 'not_applicable', 'cannot_evaluate'].map(label)
    expect(new Set(texts.map((t) => t.split(' — ')[0])).size).toBe(4)
    expect(texts[1]).toContain('Not met')
    expect(texts[2]).toContain('Not applicable')
  })

  it('cash purchase DSCR shows not applicable with its reason, never zero or fail', () => {
    const rs = [
      { criterion: 'monthly_cash_flow', target: 300, status: 'met', reason: 'ok' },
      { criterion: 'dscr', target: 1.2, status: 'not_applicable', reason: 'DSCR does not apply to cash purchases.' },
    ]
    const { w } = mountWith(results({}, rs))
    const t = w.get('[data-testid="status-dscr"]').text()
    expect(t).toContain('Not applicable')
    expect(t).toContain('DSCR does not apply to cash purchases.')
    expect(t).not.toMatch(/Not met|0\.00/)
  })

  it('the owner default is labeled "Your default" and is what Use this value sends', async () => {
    const { w } = mountWith(results({ monthly_cash_flow_target: 500, monthly_cash_flow_target_source: 'default' }))
    expect(w.get('[data-testid="source-monthly_cash_flow"]').text()).toBe('Your default: $500.00')
    expect((w.get('#crit-monthly_cash_flow').element as HTMLInputElement).placeholder).toBe('500')
    await w.get('[data-testid="use-suggested-monthly_cash_flow"]').trigger('click')
    await flushPromises()
    expect(sentCriteria()).toEqual([{ monthly_cash_flow_target: 500 }])
  })

  it('a deal value shows no source hint', () => {
    const { w } = mountWith(results({ dscr_target: 1.5, dscr_target_is_default: false, dscr_target_source: 'deal' }))
    expect(w.find('[data-testid="source-dscr"]').exists()).toBe(false)
    expect(w.get('[data-testid="criterion-dscr"]').text()).toContain('Your value: 1.50x')
  })

  it('shows no suggestion before the first result arrives', () => {
    const { w } = mountWith({})
    expect(w.find('[data-testid="source-dscr"]').exists()).toBe(false)
    expect(w.text()).not.toMatch(/Built-in|Your default/)
  })

  it('a zero owner default is a value, not unset', () => {
    const { w } = mountWith(results({ monthly_cash_flow_target: 0, monthly_cash_flow_target_source: 'default' }))
    expect(w.get('[data-testid="source-monthly_cash_flow"]').text()).toBe('Your default: $0.00')
  })
})
