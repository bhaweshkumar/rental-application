import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import PrimeVue from 'primevue/config'

import type { Inbox, InboxTask } from '@/api/client'
import { NAV } from '@/workspaceNav'
import TasksPanel from '@/components/TasksPanel.vue'
import View from '../InboxView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getInbox: vi.fn<typeof import('@/api/client').getInbox>(),
  completeTask: vi.fn<typeof import('@/api/client').completeTask>(),
  snoozeTask: vi.fn<typeof import('@/api/client').snoozeTask>(),
  listDealTasks: vi.fn<typeof import('@/api/client').listDealTasks>(),
  createDealTask: vi.fn<typeof import('@/api/client').createDealTask>(),
  updateTask: vi.fn<typeof import('@/api/client').updateTask>(),
}))
import { completeTask, createDealTask, getInbox, listDealTasks, snoozeTask, updateTask } from '@/api/client'

const t = (id: string, title: string, due = '2026-12-28'): InboxTask => ({ id, title, due_on: due, deal_id: 'd1', deal_label: 'Oak House', snoozed_until: null })
const box = (p: Partial<Inbox> = {}): Inbox => ({ overdue: [], due_today: [], upcoming: [], snoozed: [], leads: { unread: 0 }, ...p })

async function mountView(component: object = View, props = {}) {
  const Stub = { template: '<i />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: Stub }, { path: '/app/deals', component: Stub }, { path: '/app/deals/:id/:step', name: 'deal-step', component: Stub }],
  })
  await router.push('/')
  const w = mount(component, { props, attachTo: document.body, global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return w
}
beforeEach(() => vi.resetAllMocks())

describe('InboxView (REQ-2713, REQ-2714)', () => {
  it('shows the empty state', async () => {
    vi.mocked(getInbox).mockResolvedValue(box())
    const w = await mountView()
    expect(w.get('[data-testid=inbox-empty]').text()).toBe('Nothing to follow up.')
    expect(w.get('[data-testid=inbox-empty]').classes()).toContain('empty-state')
  })

  it('orders groups overdue, due today, snoozed, upcoming, leads and links the deal', async () => {
    vi.mocked(getInbox).mockResolvedValue(
      box({ upcoming: [t('4', 'D')], snoozed: [t('3', 'C')], due_today: [t('2', 'B')], overdue: [t('1', 'A', '2026-12-20')], leads: { unread: 2 } }),
    )
    const w = await mountView()
    expect(w.findAll('h2').map((h) => h.text())).toEqual(['Overdue', 'Due today', 'Snoozed', 'Upcoming (next 14 days)', 'Leads'])
    const row = w.get('[data-testid=task-1]')
    expect(row.text()).toContain('Dec 20, 2026')
    expect(row.get('a').text()).toBe('Oak House')
    expect(w.get('[data-testid=inbox-leads] a').attributes('href')).toContain('leads=new')
  })

  it('buttons are native and named with the task title; completing focuses the next row', async () => {
    vi.mocked(getInbox).mockResolvedValueOnce(box({ due_today: [t('1', 'First'), t('2', 'Second')] }))
    vi.mocked(completeTask).mockResolvedValue({} as never)
    const w = await mountView()
    const buttons = w.findAll('[data-testid=task-1] button')
    expect(buttons.map((b) => b.attributes('aria-label'))).toEqual(['Complete First', 'Snooze First'])
    vi.mocked(getInbox).mockResolvedValueOnce(box({ due_today: [t('2', 'Second')] }))
    await w.get('[data-testid=task-1] [data-action=complete]').trigger('click')
    await flushPromises()
    expect(document.activeElement).toBe(w.get('[data-testid=task-2] button').element)
    vi.mocked(getInbox).mockResolvedValueOnce(box())
    await w.get('[data-testid=task-2] [data-action=complete]').trigger('click')
    await flushPromises()
    expect(w.find('[data-testid=inbox-empty]').exists()).toBe(true)
    expect(document.activeElement).toBe(w.get('h1').element)
  })

  it('snooze offers Tomorrow, Next week and a date; Tomorrow sends a UTC instant', async () => {
    vi.mocked(getInbox).mockResolvedValue(box({ due_today: [t('1', 'First')] }))
    vi.mocked(snoozeTask).mockResolvedValue({} as never)
    const w = await mountView()
    await w.get('[data-action=snooze]').trigger('click')
    const group = w.get('[role=group]')
    expect(group.findAll('button').map((b) => b.attributes('aria-label'))).toEqual(['Tomorrow for First', 'Next week for First', 'Snooze to date for First'])
    expect(group.find('input[type=date]').exists()).toBe(true)
    await group.findAll('button')[0]!.trigger('click')
    await flushPromises()
    expect(vi.mocked(snoozeTask).mock.calls[0]![1]).toMatch(/Z$/)
  })
})

describe('TasksPanel (REQ-2715)', () => {
  const task = { id: 'x', deal_id: 'd1', title: 'Call agent', due_on: null, status: 'open' as const, snoozed_until: null, completed_at: null, created_at: null, updated_at: null }

  it('lists tasks with full actions, refreshes after Enter submits an add', async () => {
    vi.mocked(listDealTasks).mockResolvedValueOnce({ items: [task] })
    vi.mocked(createDealTask).mockResolvedValue(task)
    const w = await mountView(TasksPanel, { dealId: 'd1' })
    expect(w.findAll('[data-testid=task-x] button').map((b) => b.attributes('aria-label'))).toEqual([
      'Complete Call agent', 'Snooze Call agent', 'Edit Call agent', 'Delete Call agent',
    ])
    vi.mocked(listDealTasks).mockResolvedValueOnce({ items: [task, { ...task, id: 'y', title: 'Second' }] })
    await w.get('input[maxlength]').setValue('Second')
    await w.get('form.add').trigger('submit')
    await flushPromises()
    expect(createDealTask).toHaveBeenCalledWith('d1', { title: 'Second', due_on: null })
    expect(w.findAll('li')).toHaveLength(2)
  })

  it('edit saves the new title and due date through updateTask', async () => {
    vi.mocked(listDealTasks).mockResolvedValue({ items: [task] })
    vi.mocked(updateTask).mockResolvedValue({ ...task, title: 'Call lender' })
    const w = await mountView(TasksPanel, { dealId: 'd1' })
    await w.get('[data-action=edit]').trigger('click')
    await w.get('form.edit input[maxlength]').setValue('Call lender')
    await w.get('form.edit').trigger('submit')
    await flushPromises()
    expect(updateTask).toHaveBeenCalledWith('x', { title: 'Call lender', due_on: null })
  })

  it('an empty title shows a message and sends nothing', async () => {
    vi.mocked(listDealTasks).mockResolvedValue({ items: [] })
    const w = await mountView(TasksPanel, { dealId: 'd1' })
    await w.get('form.add').trigger('submit')
    expect(w.get('[role=alert]').text()).toBe('Enter a task title.')
    expect(createDealTask).not.toHaveBeenCalled()
  })
})

describe('nav (REQ-2712)', () => {
  it('inbox is live and keeps its route name', () => {
    const e = NAV.find((n) => n.id === 'inbox')!
    expect(e.status).toBe('live')
    expect(e.routes).toEqual(['module-inbox'])
  })
})
