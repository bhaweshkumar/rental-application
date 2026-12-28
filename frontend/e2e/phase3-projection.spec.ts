import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// Phase 3 projection journeys (docs/specs/phase-3-proforma-dcf-spec.md, Amendment A1, REQ-009). Money values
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

test('defaults are labeled, year 1 matches hand figures, saving a value flips its label', async ({ page, request }) => {
  const id = await create(request)
  await put(request, id, BASE)
  await page.goto(`/app/deals/${id}/analysis`)
  const proj = page.getByTestId('projection')
  await expect(proj).toContainText('No selling costs are included')
  await expect(page.getByTestId('proj-source-holding_period_years')).toContainText('default assumption')
  await expect(proj.locator('tbody tr')).toHaveCount(5)
  // Year 1: GPR (2,400 + 50) x 12 = 29,400; vacancy 6% = 1,764; EGI 27,636; OpEx 8,100; NOI 19,536;
  // debt service 150,000 at 7% for 30 years = 11,975.44; CFBT 7,560.56.
  const y1 = proj.locator('tbody tr').first()
  for (const v of ['$29,400.00', '$1,764.00', '$27,636.00', '$8,100.00', '$19,536.00', '$11,975.44', '$7,560.56']) await expect(y1).toContainText(v)
  await expect(page.getByTestId('proj-payoff')).not.toHaveText('Unavailable')

  await fill(page, 'Holding period', '3')
  await expect(proj.locator('tbody tr')).toHaveCount(3)
  await expect(page.getByTestId('proj-source-holding_period_years')).toContainText('your saved value')
  await expect(page.getByTestId('proj-source-exit_cap_rate_pct')).toContainText('default assumption')
  await page.reload()
  await expect(proj.locator('tbody tr')).toHaveCount(3)
})

test('cash purchase shows no loan payoff', async ({ page, request }) => {
  const id = await create(request)
  await put(request, id, { ...BASE, financing: { purchase_mode: 'cash' } })
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('proj-payoff')).toHaveText('No loan')
})

test('unknown rent: projection is unavailable with reasons, never 0', async ({ page, request }) => {
  const id = await create(request)
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('proj-status')).toContainText('unavailable')
  await expect(page.getByTestId('proj-reasons')).toContainText('gross rent is unknown')
  for (const t of ['proj-npv', 'proj-irr', 'proj-terminal', 'proj-payoff']) await expect(page.getByTestId(t)).toHaveText('Unavailable')
  await expect(page.getByTestId('projection').locator('table')).toHaveCount(0)
})

test('out-of-range projection values are rejected in the form and not saved', async ({ page, request }) => {
  const id = await create(request)
  await put(request, id, BASE)
  await page.goto(`/app/deals/${id}/analysis`)
  for (const [label, bad] of [['Holding period', '31'], ['Annual rent growth', '-1'], ['Exit cap rate', '0']] as const) {
    const f = page.getByLabel(label, { exact: true })
    await f.fill(bad)
    await f.blur()
    await expect(page.locator('.field-error').first()).toBeVisible()
    await f.fill('')
  }
  await expect(page.getByTestId('proj-source-holding_period_years')).toContainText('default assumption')
})
