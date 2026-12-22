import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import { ApiError, getDecisionReadiness, recordDecision, type DecisionReadiness, type EvaluationDetail } from '@/api/client'
import { useEvaluationStore } from '@/stores/evaluation'
import DecisionStep from '../steps/DecisionStep.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getDecisionReadiness: vi.fn<typeof import('@/api/client').getDecisionReadiness>(),
  recordDecision: vi.fn<typeof import('@/api/client').recordDecision>(),
}))
const readinessMock = vi.mocked(getDecisionReadiness)
const recordMock = vi.mocked(recordDecision)

const READY: DecisionReadiness = {
  revision: 1, status: 'pass', reasons: ['Monthly cash flow meets or exceeds the $300 passive-income target.'],
  missing_fields: [], missing_fields_by_step: {}, warnings: [], decisions: {}, latest_decision: null,
}
const BLOCKED: DecisionReadiness = {
  ...READY, status: 'investigate', reasons: ['Required inputs are missing.'],
  missing_fields: ['purchase_price'], missing_fields_by_step: { property: ['purchase_price'] },
}
const WARNED: DecisionReadiness = {
  ...READY, warnings: [{ code: 'RENT_ZERO', message: 'Monthly rent is zero.', fields: ['monthly_rent'] }],
}

const detail: EvaluationDetail = { id: 'e1', name: 'Oak', current_step: 'decision', revision: 1, inputs: {}, results: {} } as unknown as EvaluationDetail

async function mountWith(readiness: DecisionReadiness) {
  readinessMock.mockResolvedValue(readiness)
  const evaluation = useEvaluationStore()
  evaluation.load(detail)
  const wrapper = mount(DecisionStep, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
  await flushPromises()
  return wrapper
}

describe('DecisionStep', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('blocks pursue with a text reason and links to the missing step', async () => {
    const w = await mountWith(BLOCKED)
    expect(w.get('[data-testid="decide-pursue"]').attributes('aria-disabled')).toBe('true')
    expect(w.get('#why-pursue').text()).toContain('Fill in the missing fields first')
    expect(w.get('#missing-h').element.parentElement?.textContent).toContain('Property')
    expect(w.get('[data-testid="decide-investigate_further"]').attributes('aria-disabled')).toBeUndefined()
  })

  it('keeps pursue blocked until the current warning is acknowledged', async () => {
    const w = await mountWith(WARNED)
    expect(w.get('[data-testid="decide-pursue"]').attributes('aria-disabled')).toBe('true')
    await w.get('input[name="RENT_ZERO"]').setValue(true)
    expect(w.get('[data-testid="decide-pursue"]').attributes('aria-disabled')).toBeUndefined()
  })

  it('never shows "recorded" when the server returns INCOMPLETE_DECISION', async () => {
    const w = await mountWith(READY)
    recordMock.mockRejectedValue(new ApiError(422, 'INCOMPLETE_DECISION', 'Incomplete', []))
    await w.get('[data-testid="decide-pursue"]').trigger('click')
    await flushPromises()
    expect(w.get('[data-testid="decision-message"]').text()).toBe('Required fields are missing. The decision was not recorded.')
    expect(w.text()).not.toContain('Recorded: pursue.')
  })

  it('shows success and clears notes after a recorded decision', async () => {
    const w = await mountWith(READY)
    recordMock.mockResolvedValue({ id: 'd1', decision_type: 'pursue', verdict_status: 'pass', revision: 1, created_at: '2026-12-21T00:00:00Z', outdated: false })
    await w.get('#decision-notes').setValue('Looks good')
    await w.get('[data-testid="decide-pursue"]').trigger('click')
    await flushPromises()
    expect(w.get('[data-testid="decision-message"]').text()).toBe('Recorded: pursue.')
    expect((w.get('#decision-notes').element as HTMLTextAreaElement).value).toBe('')
  })
})
