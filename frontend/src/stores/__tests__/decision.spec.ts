import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { ApiError, getDecisionReadiness, recordDecision, type DecisionReadiness } from '@/api/client'
import { useDecisionStore } from '@/stores/decision'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getDecisionReadiness: vi.fn<typeof import('@/api/client').getDecisionReadiness>(),
  recordDecision: vi.fn<typeof import('@/api/client').recordDecision>(),
}))

const readinessMock = vi.mocked(getDecisionReadiness)
const recordMock = vi.mocked(recordDecision)

const READY: DecisionReadiness = {
  revision: 1, status: 'pass', reasons: [], missing_fields: [], missing_fields_by_step: {},
  warnings: [{ code: 'VACANCY_ZERO', message: '', fields: ['vacancy_pct'] }],
  decisions: {}, latest_decision: null,
}

describe('decision readiness rules', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('blocks pursue and pass until every warning is acknowledged', async () => {
    readinessMock.mockResolvedValue(READY)
    const decision = useDecisionStore()
    await decision.load('e1')

    expect(decision.blockedReason('pursue')).toBe('Acknowledge the warnings below first.')
    decision.toggleAcknowledged('VACANCY_ZERO', true)
    expect(decision.blockedReason('pursue')).toBeNull()
    expect(decision.blockedReason('investigate_further')).toBeNull()
  })

  it('blocks pursue while fields are missing', async () => {
    readinessMock.mockResolvedValue({ ...READY, warnings: [], missing_fields: ['purchase_price'] })
    const decision = useDecisionStore()
    await decision.load('e1')

    expect(decision.blockedReason('pass')).toMatch(/missing/)
    expect(decision.blockedReason('investigate_further')).toBeNull()
  })

  it('never reports recorded when the server refuses', async () => {
    readinessMock.mockResolvedValue({ ...READY, warnings: [] })
    recordMock.mockRejectedValue(new ApiError(422, 'INCOMPLETE_DECISION', 'blocked'))
    const decision = useDecisionStore()
    await decision.load('e1')
    const evaluation = (await import('@/stores/evaluation')).useEvaluationStore()
    evaluation.load({ id: 'e1', name: 'Oak', current_step: 'decision', revision: 1, inputs: {}, results: {} } as never)

    await decision.submit('e1', 'pursue')

    expect(decision.phase).toBe('blocked')
    expect(decision.recorded).toBeNull()
  })
})
