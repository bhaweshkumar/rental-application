import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import { ApiError } from '@/api/client'
import LocalMetricsPanel from '../LocalMetricsPanel.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getLocalMetrics: vi.fn<typeof import('@/api/client').getLocalMetrics>(),
}))
import { getLocalMetrics } from '@/api/client'
const get = vi.mocked(getLocalMetrics)
const mountIt = async () => {
  const w = mount(LocalMetricsPanel, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return w
}
beforeEach(() => get.mockReset())

describe('LocalMetricsPanel', () => {
  it('renders each month with totals and the complete vs gaps split', async () => {
    get.mockResolvedValue({
      '2026-11': { investors: 1, pursue: 1, pass: 0, investigate_further: 0, complete_decisions: 1, decisions_with_gaps: 0 },
      '2026-12': { investors: 1, pursue: 2, pass: 1, investigate_further: 3, complete_decisions: 2, decisions_with_gaps: 3 },
    })
    const w = await mountIt()
    const cells = (m: string) => w.findAll(`[data-testid="metrics-${m}"] td`).map((c) => c.text())
    expect(cells('2026-12')).toEqual(['6', '2', '1', '3', '2', '3'])
    expect(cells('2026-11')).toEqual(['1', '1', '0', '0', '1', '0'])
    expect(w.findAll('tbody th')[0]!.text()).toBe('2026-12') // newest first
    expect(w.text()).toContain('Decisions with visible gaps are counted separately from complete pursue/pass decisions')
    expect(w.text()).toContain('not a verified count of unique investors')
  })

  it('shows an empty state with no decisions', async () => {
    get.mockResolvedValue({})
    const w = await mountIt()
    expect(w.get('[data-testid="metrics-empty"]').text()).toContain('No decisions recorded yet')
    expect(w.find('table').exists()).toBe(false)
  })

  it('shows an error, not zeros, when the request fails, and recovers on retry', async () => {
    get.mockRejectedValueOnce(new ApiError(0, 'NETWORK', 'Could not reach the server.'))
    const w = await mountIt()
    expect(w.get('[data-testid="metrics-error"]').text()).toContain('Could not reach the server.')
    expect(w.find('table').exists()).toBe(false)
    expect(w.find('[data-testid="metrics-empty"]').exists()).toBe(false)
    get.mockResolvedValue({})
    await w.get('button').trigger('click')
    await flushPromises()
    expect(w.find('[data-testid="metrics-error"]').exists()).toBe(false)
  })
})
