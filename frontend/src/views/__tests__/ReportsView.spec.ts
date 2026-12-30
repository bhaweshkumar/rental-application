import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

import { listEvaluations } from '@/api/client'
import ReportsView from '../ReportsView.vue'

vi.mock('vue-router', () => ({ RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } }))
vi.mock('@/api/client', async (orig) => ({ ...(await orig<typeof import('@/api/client')>()), listEvaluations: vi.fn<typeof import('@/api/client').listEvaluations>() }))
const listMock = vi.mocked(listEvaluations)
const item = (o: object) => ({ id: 'd1', name: 'Oak', address: '1 Oak St', current_step: 'property', complete: true, updated_at: null, revision: 1, strategy: 'ltr', latest_analysis_at: null, ...o })
const list = (items: object[]) => listMock.mockResolvedValue({ items: items as never, counts: { total: items.length, incomplete: 0 } })

beforeEach(() => listMock.mockReset())

describe('ReportsView (REQ-1502)', () => {
  it('lists a deal with an analysis and links to its report', async () => {
    list([item({ latest_analysis_at: '2026-12-21T09:00:00Z' })])
    const w = mount(ReportsView as never)
    await flushPromises()
    expect(w.get('a.open').attributes('href')).toBe('/app/reports/d1')
    expect(w.text()).not.toContain('No analysis yet')
  })

  it('a deal without an analysis says so and has no link; one list call only', async () => {
    list([item({})])
    const w = mount(ReportsView as never)
    await flushPromises()
    expect(w.text()).toContain('No analysis yet')
    expect(w.find('a.open').exists()).toBe(false)
    expect(listMock).toHaveBeenCalledTimes(1)
  })

  it('H7-D1: the scrollable table wrapper is a focusable, labeled region', async () => {
    list([item({})])
    const w = mount(ReportsView as never)
    await flushPromises()
    const wrap = w.get('.table-wrap')
    expect(wrap.attributes('tabindex')).toBe('0')
    expect(wrap.attributes('role')).toBe('region')
    expect(wrap.attributes('aria-label')).toBe('Reports list scroll area')
  })

  it('empty list shows an empty state linking to New analysis', async () => {
    list([])
    const w = mount(ReportsView as never)
    await flushPromises()
    expect(w.get('[data-testid="reports-empty"] a').attributes('href')).toBe('/app/deals/new')
  })

  it('shows an error with retry', async () => {
    listMock.mockRejectedValueOnce(new Error('x'))
    list([])
    const w = mount(ReportsView as never)
    await flushPromises()
    expect(w.get('[role="alert"]').text()).toContain('Could not load')
    await w.get('button').trigger('click')
    await flushPromises()
    expect(listMock).toHaveBeenCalledTimes(2)
  })
})
