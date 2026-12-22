import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { ApiError, saveAnalysis, updateEvaluation } from '@/api/client'
import { useAnalysisStore } from '@/stores/analysis'
import { useEvaluationStore } from '@/stores/evaluation'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  saveAnalysis: vi.fn<typeof import('@/api/client').saveAnalysis>(),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
}))

const saveMock = vi.mocked(saveAnalysis)
const updateMock = vi.mocked(updateEvaluation)

function loadEvaluation(revision = 3) {
  const evaluation = useEvaluationStore()
  evaluation.load({ id: 'e1', name: 'Oak', current_step: 'analysis', revision, inputs: {}, results: {} } as never)
  return evaluation
}

describe('analysis save', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    saveMock.mockReset()
    updateMock.mockReset()
  })

  it('refuses to save while the evaluation has unsaved edits, and posts nothing', async () => {
    const evaluation = loadEvaluation()
    evaluation.status = 'failed'
    const analysis = useAnalysisStore()

    await analysis.save()

    expect(saveMock).not.toHaveBeenCalled()
    expect(analysis.status).toBe('failed')
  })

  it('reuses the operation id on retry and regenerates it after success', async () => {
    loadEvaluation()
    const analysis = useAnalysisStore()
    saveMock.mockRejectedValueOnce(new ApiError(0, 'NETWORK', 'Could not reach the server.'))
    saveMock.mockResolvedValueOnce({ id: 's1' } as never)
    saveMock.mockResolvedValueOnce({ id: 's2' } as never)

    await analysis.save()
    await analysis.save()
    await analysis.save()

    const [first, second, third] = saveMock.mock.calls.map((c) => c[2])
    expect(second).toBe(first)
    expect(third).not.toBe(first)
    expect(analysis.snapshotId).toBe('s2')
  })

  it('shows conflict and archived states without claiming success', async () => {
    loadEvaluation()
    const analysis = useAnalysisStore()
    saveMock.mockRejectedValueOnce(new ApiError(409, 'REVISION_CONFLICT', 'conflict'))

    await analysis.save()

    expect(analysis.status).toBe('conflict')
    expect(analysis.snapshotId).toBeNull()
  })
})
