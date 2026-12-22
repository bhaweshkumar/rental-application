import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { ApiError, type EvaluationSummary } from '@/api/client'
import { useEvaluationsStore } from '../evaluations'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  listEvaluations: vi.fn<typeof import('@/api/client').listEvaluations>(),
  createEvaluation: vi.fn<typeof import('@/api/client').createEvaluation>(),
  duplicateEvaluation: vi.fn<typeof import('@/api/client').duplicateEvaluation>(),
}))
import { createEvaluation, duplicateEvaluation, listEvaluations } from '@/api/client'

const item = (id: string, complete: boolean): EvaluationSummary => ({
  id, name: id, address: 'a', current_step: 'income', complete, updated_at: null, revision: 1,
})

beforeEach(() => {
  setActivePinia(createPinia())
  vi.mocked(listEvaluations).mockReset()
})

describe('evaluations store', () => {
  it('loads items and derives complete and resumable', async () => {
    vi.mocked(listEvaluations).mockResolvedValue({
      items: [item('a', true), item('b', false), item('c', false)],
      counts: { total: 3, incomplete: 2 },
    })
    const s = useEvaluationsStore()
    await s.load()
    expect(s.complete).toBe(1)
    expect(s.resumable?.id).toBe('b')
    expect(s.error).toBeNull()
  })

  it('records error and recovers on retry', async () => {
    vi.mocked(listEvaluations).mockRejectedValueOnce(new ApiError(0, 'NETWORK', 'Could not reach the server.'))
    const s = useEvaluationsStore()
    await s.load()
    expect(s.error).toBe('Could not reach the server.')
    expect(s.loaded).toBe(false)
    vi.mocked(listEvaluations).mockResolvedValue({ items: [], counts: { total: 0, incomplete: 0 } })
    await s.load()
    expect(s.error).toBeNull()
    expect(s.loaded).toBe(true)
  })

  it('create passes through; duplicate reloads the list', async () => {
    const s = useEvaluationsStore()
    vi.mocked(createEvaluation).mockResolvedValue({ id: 'n' } as never)
    expect((await s.create({ name: 'x', address: 'y' })).id).toBe('n')
    vi.mocked(duplicateEvaluation).mockResolvedValue({ id: 'd' } as never)
    vi.mocked(listEvaluations).mockResolvedValue({ items: [item('d', false)], counts: { total: 1, incomplete: 1 } })
    await s.duplicate('a')
    expect(duplicateEvaluation).toHaveBeenCalledWith('a')
    expect(s.counts.total).toBe(1)
  })
})
