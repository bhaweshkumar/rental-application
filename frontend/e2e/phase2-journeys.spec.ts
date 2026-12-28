import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// Phase 2 journeys (docs/specs/phase-2-market-rehab-comparison-spec.md, Amendment A1): value-add, market
// assumptions, and compare. Money values are hardcoded hand calculations so Vue is never the oracle.
// Written but NOT executed in the authoring session: the owner's servers occupy :8000 and :5173, and
// Playwright reuses them. Run after stopping them: NODE_USE_SYSTEM_CA=1 npm run test:e2e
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

async function create(request: APIRequestContext, prefix = 'P2'): Promise<{ id: string; name: string }> {
  const name = `${prefix} ${tag()}`
  const res = await request.post('/api/v1/evaluations', { data: { name, address: '1 Oak St' } })
  expect(res.ok()).toBeTruthy()
  return { id: (await res.json()).data.id as string, name }
}
async function put(request: APIRequestContext, id: string, inputs: object): Promise<number> {
  const cur = await request.get(`/api/v1/evaluations/${id}`)
  const revision = (await cur.json()).data.revision as number
  const res = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: revision, inputs } })
  expect(res.ok()).toBeTruthy()
  return (await res.json()).data.revision as number
}
async function seed(request: APIRequestContext, inputs: object, prefix = 'P2') {
  const e = await create(request, prefix)
  await put(request, e.id, inputs)
  return e
}
const saved = (page: Page) => expect(page.locator('.save-status').filter({ hasText: /^\s*Saved(\s+at\b.*)?\s*$/ })).toBeVisible()
async function fill(page: Page, label: string, v: string) {
  const f = page.getByLabel(label, { exact: true })
  await f.fill(v)
  await f.blur()
  await saved(page)
}
const va = (page: Page, k: string) => page.getByTestId(`va-${k}`)

test('value-add light: 1,500 sq ft, $200,000, Light preset confirmed, 10% contingency, ARV $250,000', async ({ page, request }) => {
  const { id } = await create(request)
  await page.goto(`/app/deals/${id}/property`)
  await fill(page, 'Square feet', '1500')
  await fill(page, 'Purchase price', '200000')

  await page.goto(`/app/deals/${id}/value_add`)
  await expect(page.getByTestId('optional-note')).toBeVisible()
  await page.getByRole('radio', { name: 'Light' }).check()
  await expect(page.getByText('Suggested for Light: $20 per sq ft')).toBeVisible()
  await page.getByTestId('use-suggested-rehab_rate_per_sqft').click()
  await saved(page)
  await fill(page, 'Contingency', '10')
  await fill(page, 'After-repair value (ARV)', '250000')

  // 1,500 x 20 = 30,000; contingency 3,000; total 33,000; all-in 233,000; equity 17,000.
  await expect(va(page, 'total_rehab')).toHaveText('$33,000.00')
  await expect(va(page, 'all_in_cost')).toHaveText('$233,000.00')
  await expect(va(page, 'equity_capture')).toHaveText('$17,000.00')
  await expect(page.getByTestId('chart-all-in')).toHaveText('$233,000.00')
  await expect(page.getByTestId('chart-arv')).toHaveText('$250,000.00')
  await expect(page.getByTestId('chart-equity')).toHaveText('$17,000.00')
  await expect(page.getByTestId('no-equity')).toHaveCount(0)
})

test('value-add heavy: 2,000 sq ft, $150,000, custom $70 rate, 15% contingency, ARV $300,000 captures no equity', async ({ page, request }) => {
  const { id } = await create(request)
  await page.goto(`/app/deals/${id}/property`)
  await fill(page, 'Square feet', '2000')
  await fill(page, 'Purchase price', '150000')

  await page.goto(`/app/deals/${id}/value_add`)
  await page.getByRole('radio', { name: 'Heavy' }).check()
  await fill(page, 'Rehab rate per square foot', '70') // custom, not the $65 Heavy preset
  await page.getByTestId('use-suggested-contingency_pct').click()
  await saved(page)
  await fill(page, 'After-repair value (ARV)', '300000')

  // 2,000 x 70 = 140,000; contingency 21,000; total 161,000; all-in 311,000; equity -11,000.
  await expect(va(page, 'total_rehab')).toHaveText('$161,000.00')
  await expect(va(page, 'all_in_cost')).toHaveText('$311,000.00')
  await expect(va(page, 'equity_capture')).toHaveText('-$11,000.00')
  await expect(page.getByTestId('chart-equity')).toHaveText('-$11,000.00')
  await expect(page.getByTestId('no-equity')).toContainText('No equity captured')
})

test('value-add is optional: Analysis and Decision work without it; a fresh evaluation is Unavailable and names sq ft', async ({ page, request }) => {
  const { id } = await seed(request, BASE)
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('incomplete')).toHaveCount(0)
  await expect(page.getByTestId('value-noi')).toHaveText('$19,536.00')
  await page.goto(`/app/deals/${id}/decision`)
  await expect(page.getByTestId('decide-pursue')).not.toHaveAttribute('aria-disabled', 'true')

  const fresh = await create(request)
  await page.goto(`/app/deals/${fresh.id}/value_add`)
  await expect(va(page, 'total_rehab')).toHaveText('Unavailable')
  await expect(page.getByTestId('va-missing')).toContainText('Square feet')
  await page.goto(`/app/deals/${fresh.id}/property`)
  await fill(page, 'Square feet', '1500')
  await page.goto(`/app/deals/${fresh.id}/value_add`)
  await expect(page.getByTestId('va-missing')).not.toContainText('Square feet')
})

test('market: phase default vacancy, override survives a phase switch, state risk labels with date and disclaimer', async ({ page, request }) => {
  const { id } = await seed(request, { ...BASE, property: { ...BASE.property, market_phase: 'Hyper-Supply' }, income: { monthly_rent: 2400, monthly_other_income: 50 } })
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('market-vacancy')).toContainText('8.00%')
  await expect(page.getByTestId('market-vacancy')).toContainText('Default for Hyper-Supply')

  await page.goto(`/app/deals/${id}/income`)
  await fill(page, 'Vacancy', '6')
  await expect(page.getByTestId('vacancy-source')).toContainText('Your override')
  await page.goto(`/app/deals/${id}/property`)
  await page.getByLabel('Market phase', { exact: true }).selectOption('Recession')
  await saved(page)
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('market-vacancy')).toContainText('6.00%')
  await expect(page.getByTestId('market-vacancy')).toContainText('Your override')

  // Risk labels are assumptions, not scores, and carry their as-of date and disclaimer.
  await page.goto(`/app/deals/${id}/property`)
  await expect(page.getByTestId('risk-label')).toContainText('Low Risk')
  await expect(page.getByTestId('risk-label')).toContainText('as of 2026-12-20')
  await expect(page.getByTestId('risk-disclaimer')).toContainText('not a legal fact, lender decision, or guarantee')
  await put(request, id, { property: { state: 'California' } })
  await page.reload()
  await expect(page.getByTestId('risk-label')).toContainText('High Risk')
  await expect(page.getByTestId('risk-label')).toContainText('as of 2026-12-20')
})

test('compare: two evaluations ranked by monthly cash flow, an unknown value shows Unknown, nothing is written', async ({ page, request }) => {
  const withArv = await seed(request, { ...BASE, value_add: { rehab_level: 'Light', rehab_rate_per_sqft: 20, contingency_pct: 10, arv: 250000 } }, 'P2 arv')
  const noArv = await seed(request, { ...BASE, purchase_price: 220000 }, 'P2 plain')
  const writes: string[] = []
  page.on('request', (r) => {
    if (r.url().includes('/api/') && r.method() !== 'GET') writes.push(`${r.method()} ${r.url()}`)
  })

  await page.goto('/app/deals/compare')
  await page.getByLabel(withArv.name).check()
  await page.getByLabel(noArv.name).check()
  await page.getByLabel('Rank by').selectOption({ label: 'Monthly Cash Flow' })
  await page.getByRole('button', { name: 'Compare', exact: true }).click()
  await expect(page.getByTestId('direction')).toContainText('Higher is better for Monthly Cash Flow')

  const row = (name: string) => page.getByRole('row').filter({ hasText: name })
  await expect(row(withArv.name)).toContainText('$233,000.00') // all-in cost
  await expect(row(withArv.name)).toContainText('$17,000.00') // equity capture
  await expect(row(noArv.name)).toContainText('Unknown') // no ARV saved: not 0
  await expect(row(noArv.name)).not.toContainText('$0.00')
  expect(writes).toEqual([])
})
