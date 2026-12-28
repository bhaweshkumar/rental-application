import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// Phase 3 Profit First journeys (docs/specs/phase-3-profit-first-spec.md, Amendment A1). Money values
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

// Hand figures: gross 2,450 x 12 = 29,400; defaults 5/15/10/70 give 1,470 / 4,410 / 2,940 / 20,580 a year.
// True OpEx: taxes 3,000 + insurance 1,200 + management 2,400 + maintenance 1,200 + other 300 = 8,100 (within 20,580).
test('profit first: default allocations, sweep schedule and disclaimer', async ({ page, request }) => {
  const id = await create(request)
  await put(request, id, BASE)
  await page.goto(`/app/deals/${id}/analysis`)
  const pf = page.getByTestId('profit-first')
  await expect(pf).toContainText('not investment, tax or banking advice')
  await expect(page.getByTestId('pf-gross')).toHaveText('$29,400.00')
  await expect(page.getByTestId('pf-opex')).toHaveText('$8,100.00')
  await expect(page.getByTestId('pf-limit')).toHaveText('$20,580.00')
  await expect(page.getByTestId('pf-opex-status')).toHaveText('Within the modeled limit')
  await expect(page.getByTestId('pf-annual-profit')).toHaveText('$1,470.00')
  await expect(page.getByTestId('pf-monthly-profit')).toHaveText('$122.50')
  await expect(page.getByTestId('pf-tenth-profit')).toHaveText('$61.25')
  await expect(page.getByTestId('pf-25th-profit')).toHaveText('$61.25')
  await expect(page.getByLabel('Profit TAP', { exact: true })).toHaveAccessibleDescription(/default/)
})

test('profit first: a total off 100 is reported, never corrected, and saved values persist', async ({ page, request }) => {
  const id = await create(request)
  await put(request, id, BASE)
  await page.goto(`/app/deals/${id}/analysis`)
  await fill(page, 'Operating expenses TAP', '69')
  await expect(page.getByTestId('pf-sum')).toHaveText('Total must equal 100%, currently 99%')
  await expect(page.getByTestId('pf-status')).toContainText('invalid')
  await expect(page.getByTestId('pf-table')).toHaveCount(0)
  await expect(page.getByLabel('Operating expenses TAP', { exact: true })).toHaveValue('69')
  await fill(page, 'Profit TAP', '6')
  await expect(page.getByTestId('pf-sum')).toHaveText('Total: 100%')
  await expect(page.getByTestId('pf-annual-profit')).toHaveText('$1,764.00')
  await expect(page.getByLabel('Profit TAP', { exact: true })).toHaveAccessibleDescription(/your saved value/)
  await page.reload()
  await expect(page.getByTestId('pf-annual-profit')).toHaveText('$1,764.00')
})

test('profit first: Operationally Bloated when OpEx exceeds the limit', async ({ page, request }) => {
  const id = await create(request)
  await put(request, id, { ...BASE, profit_first: { profit_tap_pct: 100, owners_pay_tap_pct: 0, tax_tap_pct: 0, opex_tap_pct: 0 } })
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('pf-limit')).toHaveText('$0.00')
  await expect(page.getByTestId('pf-opex-status')).toHaveText('Operationally Bloated')
})

test('profit first: unknown rent shows no figures, never 0', async ({ page, request }) => {
  const id = await create(request)
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('pf-status')).toContainText('unavailable')
  await expect(page.getByTestId('pf-gross')).toHaveCount(0)
  await expect(page.getByTestId('pf-table')).toHaveCount(0)
})
