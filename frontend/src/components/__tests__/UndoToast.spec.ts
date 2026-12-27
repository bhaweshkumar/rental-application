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
