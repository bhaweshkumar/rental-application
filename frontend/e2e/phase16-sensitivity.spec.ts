import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

// Phase 16 sensitivity grid (docs/specs/phase-16-sensitivity-grid-spec.md, REQ-1704).
const FILLED = {
  property: { state: 'Texas', asset_type: 'Single-Family', sq_ft: 1500, year_built: 1995, market_phase: 'Expansion' },
  purchase_price: 200000,
  financing: { purchase_mode: 'financed', mode: 'LTV %', ltv_pct: 75, interest_rate_pct: 7.0, term_years: 30, closing_costs_pct: 3 },
  income: { monthly_rent: 2400, monthly_other_income: 50, vacancy_pct: 6 },
  expenses: {
    annual_property_taxes: 3000, annual_insurance: 1200, monthly_hoa: 0, monthly_property_management: 200,
    monthly_maintenance_reserve: 100, monthly_owner_paid_utilities: 0, monthly_other_expenses: 25,
  },
  rent_ready_repairs: 1500,
}
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']

async function seed(request: import('@playwright/test').APIRequestContext) {
  const res = await request.post('/api/v1/evaluations', { data: { name: `P16 ${Math.random().toString(36).slice(2, 8)}`, address: '1 Oak St' } })
  const id = (await res.json()).data.id as string
  expect((await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: FILLED } })).ok()).toBeTruthy()
  return id
}

test('Sensitivity: tab opens, grid runs, base case and markers are text, nothing to save', async ({ page, request }) => {
  const id = await seed(request)
  await page.goto(`/app/deals/${id}/property`)
  await page.getByRole('link', { name: 'Sensitivity' }).click()
  await expect(page).toHaveURL(new RegExp(`/app/deals/${id}/sensitivity$`))
  await page.getByRole('button', { name: 'Run sensitivity' }).click()
  const grid = page.getByRole('region', { name: 'Sensitivity grid scroll area' })
  await expect(grid).toBeVisible()
  await expect(grid.getByTestId('sens-cell')).toHaveCount(25)
  await expect(grid.getByText('Base case')).toHaveCount(1)
  await expect(grid.getByText(/^(Meets target|Misses target)$/).first()).toBeVisible()
  await expect(page.getByText('Estimates for decision support, not guaranteed returns.')).toBeVisible()
  await expect(page.getByRole('button', { name: /save|decide|snapshot/i })).toHaveCount(0)

  await page.getByTestId('sens-metric').selectOption('cap_rate')
  await page.getByRole('button', { name: 'Run sensitivity' }).click()
  await expect(grid.getByText(/^(Meets target|Misses target)$/)).toHaveCount(0)
})

test('Sensitivity: axe scan with a grid on screen, and the grid scrolls inside its wrapper at 320px', async ({ page, request }) => {
  const id = await seed(request)
  await page.setViewportSize({ width: 320, height: 800 })
  await page.goto(`/app/deals/${id}/sensitivity`)
  await page.getByRole('button', { name: 'Run sensitivity' }).click()
  await expect(page.getByTestId('sens-cell')).toHaveCount(25)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze()
  expect(violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
  // The top bar overflows 320px on its own (Phase 13 scope); this checks the grid stays inside its wrapper.
  const wrap = await page.getByRole('region', { name: 'Sensitivity grid scroll area' }).evaluate((el) => ({
    scrolls: el.scrollWidth > el.clientWidth, right: el.getBoundingClientRect().right,
  }))
  expect(wrap.scrolls).toBe(true)
  expect(wrap.right).toBeLessThanOrEqual(320)
})

test('Sensitivity: a flip evaluation shows the not-supported message', async ({ page, request }) => {
  const res = await request.post('/api/v1/evaluations', { data: { name: 'P16 flip', address: '2 Oak St', strategy: 'flip' } })
  const id = (await res.json()).data.id as string
  await page.goto(`/app/deals/${id}/sensitivity`)
  await page.getByRole('button', { name: 'Run sensitivity' }).click()
  await expect(page.getByTestId('sens-error')).toContainText('long-term rental')
})
