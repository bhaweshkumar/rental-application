import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

import { getAnalysis } from '@/api/client'
import SnapshotView from '../SnapshotView.vue'

vi.mock('vue-router', () => ({ useRoute: () => ({ params: { id: 'e1', kind: 'analysis', recordId: 's1' } }) }))
vi.mock('@/api/client', async (orig) => ({ ...(await orig<typeof import('@/api/client')>()), getAnalysis: vi.fn<typeof import('@/api/client').getAnalysis>() }))
const getMock = vi.mocked(getAnalysis)

const base = { schema_version: 2, results: { evaluation: { status: 'pass', reasons: [], missing_fields: [], metrics: {} } }, warnings: [] }
const mountView = () => mount(SnapshotView as never, { global: { stubs: { EvaluationTabs: { template: '<nav />' }, RouterLink: { props: ['to'], template: '<a><slot /></a>' } } } })
const record = (payload: Record<string, unknown>) => ({ id: 's1', origin: 'save', revision: 2, created_at: '2026-12-21T09:00:00Z', outdated: false, payload })

describe('SnapshotView comps block', () => {
  it('REQ-1805 shows the comps evidence and label as saved', async () => {
    getMock.mockResolvedValue(record({
      ...base,
      comps: {
        items: [{}, {}, {}],
        result: { arv_suggestion: 412000, range_low: 398000, range_high: 425000, confidence: 'medium', included_count: 3 },
        accepted: { arv: 412000, low: 398000, high: 425000, comp_count: 3 },
      },
    }))
    const w = mountView()
    await flushPromises()
    expect(w.get('[data-testid="snapshot-comps"]').text()).toContain('ARV suggestion then: $412,000.00')
    expect(w.get('[data-testid="snapshot-comps-accepted"]').text()).toContain('From 3 manual comps (range $398,000.00 to $425,000.00)')
  })

  it('REQ-1805 an old snapshot without the key opens with no comps block', async () => {
    getMock.mockResolvedValue(record(base))
    const w = mountView()
    await flushPromises()
    expect(w.find('[data-testid="snapshot-comps"]').exists()).toBe(false)
    expect(w.text()).toContain('Saved analysis')
  })
})

describe('SnapshotView report link (D11)', () => {
  it('an analysis record links to its report', async () => {
    getMock.mockResolvedValue(record(base))
    const w = mountView()
    await flushPromises()
    const link = w.findComponent('[data-testid="open-report"]') as unknown as { props: (k: string) => unknown }
    expect(link.props('to')).toEqual({ path: '/app/reports/e1', query: { analysis: 's1' } })
  })
})
