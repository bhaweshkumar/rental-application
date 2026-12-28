import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// Phase 3 refinance and depreciation journeys (docs/specs/phase-3-refinance-tax-spec.md, Amendment A1). Money values
// are hand calculations so Vue is never the oracle. Written but NOT executed in the authoring session: the
// owner's servers occupy :8000 and :5173, and Playwright reuses them. Run after stopping them:
// NODE_USE_SYSTEM_CA=1 npm run test:e2e
const BASE = {
  property: { state: 'Texas', asset_type: 'Single-Family', sq_ft: 1500, year_built: 1995, market_phase: 'Expansion' },
  purchase_price: 200000,
  income: { monthly_rent: 2400, monthly_other_income: 50, vacancy_pct: 6 },
  expenses: {
    annual_property_taxes: 3000, annual_insurance: 1200, monthly_hoa: 0, monthly_property_management: 200,
    monthly_maintenance_reserve: 100, monthly_owner_paid_utilities: 0, monthly_other_expenses: 25,
  },
  rent_ready_repairs: 1500,
  financing: { purchase_mode: 'financed', mode: 'LTV %', ltv_pct: 75, interest_rate_pct: 7.0, term_years: 30, closing_costs_pct: 3 },
}
const tag = () => Math.random().toString(36).slice(2, 8)

async function create(request: APIRequestContext): Promise<string> {
  const res = await request.post('/api/v1/evaluations', { data: { name: `P3 ${tag()}`, address: '1 Oak St' } })
  expect(res.ok()).toBeTruthy()
  return (await res.json()).data.id as string
}
async function put(request: APIRequestContext, id: string, inputs: object) {
  const cur = await request.get(`/api/v1/evaluations/${id}`)
  const revision = (await cur.json()).data.revision as number
  const res = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: revision, inputs } })
  expect(res.ok()).toBeTruthy()
}
const saved = (page: Page) => expect(page.locator('.save-status').filter({ hasText: /^\s*Saved(\s+at\b.*)?\s*$/ })).toBeVisible()
async function fill(page: Page, label: string, v: string) {
  const f = page.getByLabel(label, { exact: true })
  await f.fill(v)
  await f.blur()
  await saved(page)
}

const VA = { arv: 300000, refinance_ltv_pct: 75 }

test('refinance: hand figures, closing costs unknown until entered, explicit 0 is known', async ({ page, request }) => {
  const id = await create(request)
  await put(request, id, { ...BASE, value_add: VA })
  await page.goto(`/app/deals/${id}/analysis`)
  const refi = page.getByTestId('refinance')
  await expect(page.getByTestId('refi-arv')).toHaveText('$300,000.00')
  await expect(page.getByTestId('refi-ltv')).toHaveText('75.00%')
  await expect(refi).toContainText('does not change the results')
  await expect(page.getByTestId('refi-status')).toContainText('unavailable')
  for (const t of ['refi-payoff', 'refi-closing', 'refi-cash', 'refi-remaining']) await expect(page.getByTestId(t)).toHaveText('Unavailable')

  // New loan 300,000 x 75% = 225,000. Payoff: 150,000 at 7% for 30 years after 12 months = 148,476.29.
  // Cash pulled out 225,000 - 148,476.29 - 4,000 = 72,523.71. Initial cash 57,500 is less, so no capital remains.
  await fill(page, 'Stabilization period', '12')
  await fill(page, 'Refinance closing costs', '4000')
  await expect(page.getByTestId('refi-new-loan')).toHaveText('$225,000.00')
  await expect(page.getByTestId('refi-payoff')).toHaveText('$148,476.29')
  await expect(page.getByTestId('refi-cash')).toHaveText('$72,523.71')
  await expect(page.getByTestId('refi-remaining')).toHaveText('No capital remaining')
  await fill(page, 'Refinance closing costs', '0')
  await expect(page.getByTestId('refi-closing')).toHaveText('$0.00')
  await page.reload()
  await expect(page.getByTestId('refi-closing')).toHaveText('$0.00')
})

test('refinance: cash purchase has no loan to pay off', async ({ page, request }) => {
  const id = await create(request)
  await put(request, id, { ...BASE, financing: { purchase_mode: 'cash' }, value_add: VA, refinance: { stabilization_months: 12, closing_costs: 4000 } })
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('refi-payoff')).toHaveText('No loan to pay off')
  await expect(page.getByTestId('refi-cash')).toHaveText('$221,000.00')
})

test('value-add cash out is labeled and points to Refinance', async ({ page, request }) => {
  const id = await create(request)
  await put(request, id, { ...BASE, value_add: VA })
  await page.goto(`/app/deals/${id}/value_add`)
  await expect(page.getByText('before payoff and closing costs').first()).toBeVisible()
  await expect(page.getByTestId('va-refi-pointer')).toContainText('Refinance section')
})

test('depreciation: unavailable until land share, then hand figures; cost segregation needs saved shares', async ({ page, request }) => {
  const id = await create(request)
  await put(request, id, BASE)
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('dep-status')).toContainText('unavailable')
  await expect(page.getByTestId('dep-y1-total')).toHaveText('Unavailable')
  await expect(page.getByTestId('depreciation')).toContainText('not tax advice')

  // Basis 200,000 x (1 - 20%) = 160,000; standard 160,000 / 27.5 = 5,818.18.
  await fill(page, 'Land share of purchase price', '20')
  await expect(page.getByTestId('dep-basis')).toHaveText('$160,000.00')
  await expect(page.getByTestId('dep-y1-total')).toHaveText('$5,818.18')

  // Cost segregation 15% + 10% = 25% of 160,000 = 40,000 bonus; remaining 120,000 / 27.5 = 4,363.64; total 44,363.64.
  await page.getByTestId('dep-enable').check()
  await saved(page)
  await expect(page.getByTestId('dep-status')).toContainText('unavailable')
  await page.getByTestId('use-suggested-cost_seg_5_year_pct').click()
  await page.getByTestId('use-suggested-cost_seg_15_year_pct').click()
  await expect(page.getByTestId('dep-y1-bonus')).toHaveText('$40,000.00')
  await expect(page.getByTestId('dep-y1-total')).toHaveText('$44,363.64')
  await expect(page.getByTestId('dep-remaining')).toHaveText('$120,000.00')
})

test('out-of-range refinance and depreciation values are rejected in the form', async ({ page, request }) => {
  const id = await create(request)
  await put(request, id, BASE)
  await page.goto(`/app/deals/${id}/analysis`)
  for (const [label, bad] of [['Stabilization period', '121'], ['Refinance interest rate', '101'], ['Land share of purchase price', '-1']] as const) {
    const f = page.getByLabel(label, { exact: true })
    await f.fill(bad)
    await f.blur()
    await expect(page.locator('.field-error').first()).toBeVisible()
    await f.fill('')
  }
})
