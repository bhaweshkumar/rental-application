import { expect, test, type APIRequestContext } from '@playwright/test'

// Backend fixture: backend/tests/test_evaluations_api.py FILLED. Expected strings are hardcoded
// from that math (loan 150,000 at 7% for 30 years; NOI 19,536) so Vue is never the oracle.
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

async function seed(request: APIRequestContext, fill: boolean) {
  const res = await request.post('/api/v1/evaluations', { data: { name: `AN ${Math.random().toString(36).slice(2, 8)}`, address: '1 Oak St' } })
  expect(res.ok()).toBeTruthy()
  const id = (await res.json()).data.id as string
  if (fill) {
    const put = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: FILLED } })
    expect(put.ok()).toBeTruthy()
  }
  return id
}
const value = (page: import('@playwright/test').Page, k: string) => page.getByTestId(`value-${k}`)

test('analysis shows the backend fixture values, disclaimer, and verdict', async ({ page, request }) => {
  const id = await seed(request, true)
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Analysis')
  const expected: Record<string, string> = {
    noi: '$19,536.00', cap_rate: '9.77%', cash_on_cash_return: '13.15%', dscr: '1.63x',
    monthly_cash_flow: '$630.05', total_cash_required: '$57,500.00', effective_gross_income: '$27,636.00',
    annual_operating_expenses: '$8,100.00', monthly_payment: '$997.95', annual_debt_service: '$11,975.44',
    loan_amount: '$150,000.00', down_payment: '$50,000.00', closing_costs: '$6,000.00',
  }
  for (const [k, v] of Object.entries(expected)) await expect(value(page, k)).toHaveText(v)
  await expect(page.getByTestId('verdict-status')).toContainText('Meets criteria')
  await expect(page.getByTestId('disclaimer')).toContainText('not legal, tax, or investment advice')
})

test('incomplete evaluation shows unavailable metrics with a link to the missing step', async ({ page, request }) => {
  const id = await seed(request, false)
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(value(page, 'dscr')).toHaveText('Not available yet')
  await expect(value(page, 'noi')).toHaveText('Not available yet')
  await page.getByTestId('metric-total_cash_required').getByRole('link', { name: /Purchase price/ }).click()
  await expect(page).toHaveURL(/\/property$/)
})

test('editing an input then opening Analysis shows updated results', async ({ page, request }) => {
  const id = await seed(request, true)
  await page.goto(`/app/deals/${id}/income`)
  await page.getByLabel('Monthly rent').fill('3000')
  await page.getByRole('button', { name: /^6 Analysis/ }).click()
  await expect(page).toHaveURL(/\/analysis$/)
  // EGI = (3000 + 50) * 12 * 0.94 = 34,404 (hardcoded oracle)
  await expect(value(page, 'effective_gross_income')).toHaveText('$34,404.00')
})

test('failed save keeps the user on the step with the edit, and recovers on Retry', async ({ page, request }) => {
  const id = await seed(request, true)
  await page.goto(`/app/deals/${id}/income`)
  await page.route('**/api/v1/evaluations/*', (route) => (route.request().method() === 'PUT' ? route.abort() : route.fallback()))
  await page.getByLabel('Monthly rent').fill('3000')
  // The click blurs the field (blur-save fails) and must not navigate on top of the in-flight save.
  await page.getByRole('button', { name: /^6 Analysis/ }).click()
  await expect(page.getByRole('button', { name: 'Retry' })).toBeVisible()
  await expect(page).toHaveURL(/\/income$/)
  await expect(page.locator('.save-status')).not.toContainText('Saved')
  await expect(page.getByLabel('Monthly rent')).toHaveValue('3000')
  await page.unroute('**/api/v1/evaluations/*')
  await page.getByRole('button', { name: 'Retry' }).click()
  await expect(page.locator('.save-status')).toContainText('Saved')
  await page.getByRole('button', { name: /^6 Analysis/ }).click()
  await expect(value(page, 'effective_gross_income')).toHaveText('$34,404.00')
})
