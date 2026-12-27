import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

import { useUndoToast } from '@/composables/useUndoToast'
import UndoToast from '../UndoToast.vue'

const api = useUndoToast()
const mountToast = () => mount(UndoToast, { attachTo: document.body })

beforeEach(() => vi.useFakeTimers())
afterEach(() => {
  api.dismiss()
  vi.useRealTimers()
  document.body.innerHTML = ''
})

describe('UndoToast (REQ-604)', () => {
  it('shows a status message with an Undo button, then expires at 8 seconds', async () => {
    const w = mountToast()
    api.show('Maple St archived.', async () => 'x')
    await flushPromises()
    expect(w.get('[role=status]').text()).toContain('Maple St archived.')
    expect(w.get('button').text()).toBe('Undo')
    vi.advanceTimersByTime(7999)
    await flushPromises()
    expect(w.find('[role=status]').exists()).toBe(true)
    vi.advanceTimersByTime(1)
    await flushPromises()
    expect(w.find('[role=status]').exists()).toBe(false)
  })

  it('pauses on focus and resumes with the remaining time', async () => {
    const w = mountToast()
    api.show('m', async () => 'x')
    await flushPromises()
    vi.advanceTimersByTime(5000)
    await w.get('[role=status]').trigger('focusin')
    vi.advanceTimersByTime(60000)
    await flushPromises()
    expect(w.find('[role=status]').exists()).toBe(true)
    await w.get('[role=status]').trigger('focusout')
    vi.advanceTimersByTime(2999)
    await flushPromises()
    expect(w.find('[role=status]').exists()).toBe(true)
    vi.advanceTimersByTime(1)
    await flushPromises()
    expect(w.find('[role=status]').exists()).toBe(false)
  })

  it('pauses while the pointer is over it', async () => {
    const w = mountToast()
    api.show('m', async () => 'x')
    await flushPromises()
    await w.get('[role=status]').trigger('mouseenter')
    vi.advanceTimersByTime(20000)
    await flushPromises()
    expect(w.find('[role=status]').exists()).toBe(true)
  })

  it('a newer toast replaces the older one and drops its undo', async () => {
    const first = vi.fn<() => Promise<string>>(async () => 'first undone')
    const w = mountToast()
    api.show('one', first)
    api.show('two', async () => 'second undone')
    await flushPromises()
    expect(w.findAll('[role=status]')).toHaveLength(1)
    expect(w.text()).toContain('two')
    await w.get('button').trigger('click')
    await flushPromises()
    expect(first).not.toHaveBeenCalled()
    expect(w.text()).toContain('second undone')
  })

  it('Escape dismisses', async () => {
    const w = mountToast()
    api.show('m', async () => 'x')
    await flushPromises()
    await w.get('[role=status]').trigger('keydown', { key: 'Escape' })
    expect(w.find('[role=status]').exists()).toBe(false)
  })

  it('undo success shows its own result without an Undo button', async () => {
    const w = mountToast()
    api.show('Maple St archived.', async () => 'Maple St restored to your active evaluations.')
    await flushPromises()
    await w.get('button').trigger('click')
    await flushPromises()
    expect(w.text()).toContain('Maple St restored to your active evaluations.')
    expect(w.find('button').exists()).toBe(false)
  })

  it('undo failure shows the error and no Undo button', async () => {
    const w = mountToast()
    api.show('m', async () => {
      throw new Error('Could not unarchive.')
    })
    await flushPromises()
    await w.get('button').trigger('click')
    await flushPromises()
    expect(w.text()).toContain('Could not unarchive.')
    expect(w.find('button').exists()).toBe(false)
  })
})

describe('UndoToast fix wave', () => {
  it('an undo result does not replace a newer toast (success and failure)', async () => {
    const w = mountToast()
    let resolve!: (s: string) => void
    api.show('one', () => new Promise<string>((r) => (resolve = r)))
    await flushPromises()
    const click = w.get('button').trigger('click')
    api.show('two', async () => 'x')
    resolve('one undone')
    await click
    await flushPromises()
    expect(w.text()).toContain('two')
    expect(w.text()).not.toContain('one undone')

    let reject!: (e: Error) => void
    api.show('three', () => new Promise<string>((_, r) => (reject = r)))
    await flushPromises()
    const click2 = w.get('button').trigger('click')
    api.show('four', async () => 'x')
    reject(new Error('late failure'))
    await click2
    await flushPromises()
    expect(w.text()).toContain('four')
    expect(w.text()).not.toContain('late failure')
  })

  it('two rapid Undo clicks run the inverse once with no error', async () => {
    const undo = vi.fn<() => Promise<string>>(async () => 'done')
    const w = mountToast()
    api.show('m', undo)
    await flushPromises()
    const b = w.get('button')
    void b.trigger('click')
    void b.trigger('click')
    await flushPromises()
    expect(undo).toHaveBeenCalledTimes(1)
    expect(w.text()).toContain('done')
    expect(w.find('.failed').exists()).toBe(false)
  })

  it('only one live region carries the message', async () => {
    const w = mountToast()
    api.show('Maple St archived.', async () => 'x')
    await flushPromises()
    const live = [...document.querySelectorAll('[role=status], [aria-live]')].filter((e) => e.getAttribute('aria-live') !== 'off' && e.textContent?.includes('Maple St archived.'))
    expect(live).toHaveLength(0)
    expect(w.get('[role=status]').attributes('aria-live')).toBe('off')
    expect(w.get('button').text()).toBe('Undo')
  })

  it('a replacement while hovered does not start a fresh timer until the pointer leaves', async () => {
    const w = mountToast()
    api.show('a', async () => 'x')
    await flushPromises()
    await w.get('[role=status]').trigger('mouseenter')
    api.show('b', async () => 'x')
    vi.advanceTimersByTime(30000)
    await flushPromises()
    expect(w.text()).toContain('b')
    await w.get('[role=status]').trigger('mouseleave')
    vi.advanceTimersByTime(8000)
    await flushPromises()
    expect(w.find('[role=status]').exists()).toBe(false)
  })
})
