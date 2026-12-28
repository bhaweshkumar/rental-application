import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { AnalysisDetail } from '@/api/client'
import SnapshotView from '../SnapshotView.vue'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getAnalysis: vi.fn<typeof import('@/api/client').getAnalysis>(),
}))
import { getAnalysis } from '@/api/client'

const payload = (purchase_mode: string) => ({
  strategy: 'multifamily', warnings: [{ code: 'MF_VACANCY_HIGH', message: 'x' }], assumptions: { purchase_mode },
  results: {
    evaluation: { status: 'meets_criteria', reasons: [], missing_fields: [] },
    multifamily: {
      unit_count: 4, noi: 35640, monthly_cash_flow: 2970, total_cash_needed: 510000, cash_on_cash_pct: 6.99, cap_rate_pct: 7.13, dscr: null,
      grm: 8.33, price_per_unit: 125000, noi_per_unit: 8910, expense_ratio_pct: 40, break_even_occupancy_pct: 38.08,
      by_unit_type: [{ label: '1BR', count: 2, monthly_rent: 1100, annual_gross: 26400, vacancy_pct: 5, vacancy_loss: 1320, effective_rent: 25080 }],
    },
  },
})

async function open(p: unknown) {
  vi.mocked(getAnalysis).mockResolvedValue({ id: 's1', origin: 'save', revision: 1, created_at: '2026-12-27T10:00:00Z', outdated: true, payload: p } as AnalysisDetail)
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/app/deals/:id/history/:kind/:recordId', component: SnapshotView }] })
  await router.push('/app/deals/e1/history/analysis/s1')
  const w = mount(SnapshotView, { global: { plugins: [router], stubs: { EvaluationTabs: { template: '<nav />' } } } })
  await flushPromises()
  return w
}

describe('Snapshot view for a Multifamily record (REQ-1910)', () => {
  it('renders the stored figures and by-type table, DSCR not applicable for cash, warnings and the outdated mark', async () => {
    const w = await open(payload('cash'))
    const figures = w.get('[data-testid=multifamily-figures]').text()
    expect(figures).toContain('Monthly cash flow: $2,970.00')
    expect(figures).toContain('Cap rate: 7.13%')
    expect(figures).toContain('DSCR: Not applicable')
    expect(figures).toContain('Price per unit: $125,000.00')
    expect(w.get('[data-testid=multifamily-snapshot-units]').text()).toContain('1BR')
    expect(w.get('[data-testid=snapshot-strategy]').text()).toContain('Multifamily')
    expect(w.text()).toContain('Vacancy is above 30%')
    expect(w.text()).toContain('Meets criteria')
    expect(w.text()).toContain('Outdated')
  })

  it('a financed record shows its DSCR ratio', async () => {
    const p = payload('financed')
    p.results.multifamily.dscr = 1.78 as never
    expect((await open(p)).get('[data-testid=multifamily-figures]').text()).toContain('DSCR: 1.78x')
  })
})
