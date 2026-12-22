import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { mount } from '@vue/test-utils'

import { ApiError, type EvaluationDetail } from '@/api/client'
import SaveStatus from '@/components/SaveStatus.vue'
import { useEvaluationStore } from '../evaluation'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  updateEvaluation: vi.fn<typeof import('@/api/client').updateEvaluation>(),
  getEvaluation: vi.fn<typeof import('@/api/client').getEvaluation>(),
}))
import { getEvaluation, updateEvaluation } from '@/api/client'

const update = vi.mocked(updateEvaluation)
const get = vi.mocked(getEvaluation)

const detail = (revision: number, inputs: Record<string, unknown> = {}): EvaluationDetail => ({
  id: 'e1',
  name: 'Home',
  current_step: 'property',
  revision,
  inputs,
  results: { r: revision },
})

const deferred = <T>() => {
  let resolve!: (v: T) => void
  let reject!: (e: unknown) => void
  const promise = new Promise<T>((res, rej) => ((resolve = res), (reject = rej)))
  return { promise, resolve, reject }
}

const conflict = () =>
  new ApiError(409, 'REVISION_CONFLICT', 'conflict', [{ code: 'REVISION_CONFLICT', current_revision: 7 }])

const setup = () => {
  const s = useEvaluationStore()
  s.load(detail(1, { property: { address: 'a' } }))
  return s
}

beforeEach(() => {
  setActivePinia(createPinia())
  vi.useFakeTimers()
  update.mockReset()
  get.mockReset()
})
afterEach(() => vi.useRealTimers())

describe('autosave state machine', () => {
  it('idle -> dirty on edit', () => {
    const s = setup()
    expect(s.status).toBe('idle')
    s.setInput('property', 'address', 'b')
    expect(s.status).toBe('dirty')
    expect(s.draft.property).toEqual({ address: 'b' })
  })

  it('dirty -> saving at 800 ms, not at 799 ms', async () => {
    update.mockReturnValue(new Promise(() => {}))
    const s = setup()
    s.setInput('property', 'address', 'b')
    await vi.advanceTimersByTimeAsync(799)
    expect(update).not.toHaveBeenCalled()
    expect(s.status).toBe('dirty')
    await vi.advanceTimersByTimeAsync(1)
    expect(update).toHaveBeenCalledTimes(1)
    expect(s.status).toBe('saving')
  })

  it('rapid edits reset the debounce: exactly one request with partial groups', async () => {
    update.mockResolvedValue(detail(2))
    const s = setup()
    s.setInput('property', 'address', 'b')
    await vi.advanceTimersByTimeAsync(500)
    s.setInput('income', 'monthly_rent', 1000)
    await vi.advanceTimersByTimeAsync(500)
    expect(update).not.toHaveBeenCalled()
    await vi.advanceTimersByTimeAsync(300)
    expect(update).toHaveBeenCalledTimes(1)
    expect(update).toHaveBeenCalledWith('e1', {
      expected_revision: 1,
      current_step: 'property',
      inputs: { property: { address: 'b' }, income: { monthly_rent: 1000 } },
    })
  })

  it('flush saves immediately and cancels the timer', async () => {
    update.mockResolvedValue(detail(2))
    const s = setup()
    s.setInput('property', 'address', 'b')
    await s.flush()
    expect(update).toHaveBeenCalledTimes(1)
    await vi.advanceTimersByTimeAsync(2000)
    expect(update).toHaveBeenCalledTimes(1)
  })

  it('saving -> saved stores new revision and results', async () => {
    update.mockResolvedValue(detail(2, { property: { address: 'b' } }))
    const s = setup()
    s.setInput('property', 'address', 'b')
    await s.flush()
    expect(s.status).toBe('saved')
    expect(s.revision).toBe(2)
    expect(s.results).toEqual({ r: 2 })
    expect(s.draft).toEqual({ property: { address: 'b' } })
  })

  it('edit during saving triggers a second save with the new revision and keeps the newer edit', async () => {
    const first = deferred<EvaluationDetail>()
    update.mockReturnValueOnce(first.promise).mockResolvedValueOnce(detail(3))
    const s = setup()
    s.setInput('property', 'address', 'b')
    const p = s.flush()
    s.setInput('property', 'address', 'c')
    expect(s.status).toBe('dirty')
    await vi.advanceTimersByTimeAsync(2000)
    expect(update).toHaveBeenCalledTimes(1) // never two at once
    first.resolve(detail(2, { property: { address: 'b' } }))
    await p
    await vi.advanceTimersByTimeAsync(0)
    expect(update).toHaveBeenCalledTimes(2)
    expect(update.mock.calls[1]![1]).toMatchObject({ expected_revision: 2, inputs: { property: { address: 'c' } } })
    expect(s.revision).toBe(3)
    expect(s.status).toBe('saved')
  })

  it('setStep during a blur-save waits for it and reports its failure', async () => {
    const first = deferred<EvaluationDetail>()
    update.mockReturnValueOnce(first.promise)
    const s = setup()
    s.setInput('property', 'address', 'b')
    void s.flush() // blur-save now in flight
    let settled = false
    const p = s.setStep('income').then(() => (settled = true))
    await vi.advanceTimersByTimeAsync(0)
    expect(settled).toBe(false) // must not resolve while the save is in flight
    first.reject(new ApiError(0, 'NETWORK', 'down'))
    await p
    expect(s.status).toBe('failed')
    expect(s.statusText).not.toContain('Saved')
  })

  it('setStep during an in-flight save persists the new step afterwards', async () => {
    const first = deferred<EvaluationDetail>()
    update.mockReturnValueOnce(first.promise).mockResolvedValueOnce(detail(3))
    const s = setup()
    s.setInput('property', 'address', 'b')
    void s.flush()
    const p = s.setStep('income')
    first.resolve(detail(2))
    await p
    expect(update).toHaveBeenCalledTimes(2)
    expect(update.mock.calls[1]![1]).toMatchObject({ expected_revision: 2, current_step: 'income' })
    expect(s.status).toBe('saved')
  })

  it('failed keeps the draft, never reports saved, retry succeeds', async () => {
    update.mockRejectedValueOnce(new ApiError(0, 'NETWORK', 'down')).mockResolvedValueOnce(detail(2))
    const s = setup()
    s.setInput('property', 'address', 'b')
    await s.flush()
    expect(s.status).toBe('failed')
    expect(s.error?.code).toBe('NETWORK')
    expect(s.draft.property).toEqual({ address: 'b' })
    expect(s.statusText).not.toContain('Saved')
    await s.retry()
    expect(update.mock.calls[1]![1]).toMatchObject({ expected_revision: 1, inputs: { property: { address: 'b' } } })
    expect(s.status).toBe('saved')
  })

  it('409 -> conflict with current revision', async () => {
    update.mockRejectedValueOnce(conflict())
    const s = setup()
    s.setInput('property', 'address', 'b')
    await s.flush()
    expect(s.status).toBe('conflict')
    expect(s.conflict).toEqual({ currentRevision: 7 })
  })

  it('reloadFromServer discards the draft', async () => {
    update.mockRejectedValueOnce(conflict())
    get.mockResolvedValueOnce(detail(7, { property: { address: 'srv' } }))
    const s = setup()
    s.setInput('property', 'address', 'b')
    await s.flush()
    await s.reloadFromServer()
    expect(s.draft).toEqual({ property: { address: 'srv' } })
    expect(s.revision).toBe(7)
    expect(s.status).toBe('saved')
    expect(s.conflict).toBeNull()
  })

  it('overwrite re-sends with the conflict current_revision', async () => {
    update.mockRejectedValueOnce(conflict()).mockResolvedValueOnce(detail(8))
    const s = setup()
    s.setInput('property', 'address', 'b')
    await s.flush()
    await s.overwrite()
    expect(update.mock.calls[1]![1]).toMatchObject({ expected_revision: 7, inputs: { property: { address: 'b' } } })
    expect(s.revision).toBe(8)
    expect(s.status).toBe('saved')
  })
})

describe('SaveStatus', () => {
  const text = async (setupFn: (s: ReturnType<typeof setup>) => Promise<void> | void) => {
    setActivePinia(createPinia()) // fresh store: an earlier hung save must not leak
    const s = setup()
    await setupFn(s)
    const w = mount(SaveStatus)
    await nextTick()
    return w
  }

  it('renders a polite live region per state', async () => {
    update.mockReset()
    let w = await text(() => {})
    expect(w.attributes('role')).toBe('status')
    expect(w.attributes('aria-live')).toBe('polite')

    w = await text((s) => s.setInput('property', 'address', 'b'))
    expect(w.text()).toContain('Unsaved changes')

    update.mockReturnValue(new Promise(() => {}))
    w = await text((s) => {
      s.setInput('property', 'address', 'b')
      void s.flush()
    })
    expect(w.text()).toContain('Saving…')

    update.mockResolvedValue(detail(2))
    w = await text(async (s) => {
      s.setInput('property', 'address', 'b')
      await s.flush()
    })
    expect(w.text()).toContain('Saved')
  })

  it('failed text never contains "Saved"; offers Retry', async () => {
    update.mockRejectedValue(new ApiError(500, 'HTTP_500', 'boom'))
    const w = await text(async (s) => {
      s.setInput('property', 'address', 'b')
      await s.flush()
    })
    expect(w.text()).toContain('Not saved — retry. Your changes are kept.')
    expect(w.text()).not.toContain('Saved')
    update.mockResolvedValue(detail(2))
    await w.find('button').trigger('click')
    await vi.advanceTimersByTimeAsync(0)
    expect(update).toHaveBeenCalledTimes(2)
  })

  it('conflict shows Reload and Overwrite buttons', async () => {
    update.mockRejectedValue(conflict())
    const w = await text(async (s) => {
      s.setInput('property', 'address', 'b')
      await s.flush()
    })
    expect(w.findAll('button').map((b) => b.text())).toEqual(['Reload', 'Overwrite'])
    expect(w.text()).not.toContain('Saved')
  })
})
