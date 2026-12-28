import { expect, test, type APIRequestContext } from '@playwright/test'

// Phase 22 UI polish (docs/specs/phase-22-ui-polish-spec.md, REQ-2301 to REQ-2306).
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

async function seed(request: APIRequestContext, name: string) {
  const id = (await (await request.post('/api/v1/evaluations', { data: { name, address: '1 Oak St' } })).json()).data.id as string
  const rev = (await (await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: FILLED } })).json()).data.revision as number
  const r = await request.post(`/api/v1/evaluations/${id}/analyses`, { data: { expected_revision: rev, operation_id: crypto.randomUUID() } })
  expect(r.ok()).toBeTruthy()
  return id
}

test('Report: reasons print once and Key figures money has $', async ({ page, request }) => {
  const id = await seed(request, `P22 report ${Math.random().toString(36).slice(2, 8)}`)
  await page.goto(`/app/reports/${id}`)
  await expect(page.getByTestId('report-kpis')).toBeVisible()
  const reasons = await page.getByTestId('report-reasons').locator('li').allTextContents()
  expect(new Set(reasons).size).toBe(reasons.length)
  await expect(page.getByTestId('report-criteria')).toHaveCount(0)
  for (const label of ['Net operating income (per year)', 'Effective gross income (per year)', 'Monthly cash flow (per month)']) {
    await expect(page.getByTestId('report-kpis').getByRole('row').filter({ hasText: label }).getByRole('cell')).toHaveText(/^-?\$[\d,]+\.\d{2}$/)
  }
})

test('Sensitivity: words, legend, select height and deal-name crumb', async ({ page, request }) => {
  const name = `P22 sens ${Math.random().toString(36).slice(2, 8)}`
  const id = await seed(request, name)
  await page.goto(`/app/deals/${id}/sensitivity`)
  const crumbs = page.getByRole('navigation', { name: 'Breadcrumb' })
  await expect(crumbs.getByRole('link', { name })).toHaveAttribute('href', `/app/deals/${id}/property`)
  for (const t of ['sens-first', 'sens-second']) {
    expect((await page.getByTestId(t).boundingBox())!.height).toBeGreaterThanOrEqual(24)
  }
  await page.getByRole('button', { name: 'Run sensitivity' }).click()
  const cells = page.getByTestId('sens-cell')
  await expect(cells).toHaveCount(25)
  await expect(page.getByTestId('sens-legend')).toContainText('not whether it meets the target')
  await expect(page.getByText(/^(Pass|Fail)$/)).toHaveCount(0)
  await expect(cells.getByText(/^(Meets target|Misses target)$/).first()).toBeVisible()
})

test('Quick verdict crumb has no Deal; Analysis KPI value stays on one line', async ({ page, request }) => {
  await page.goto('/app/deals/quick')
  await expect(page.getByRole('navigation', { name: 'Breadcrumb' }).getByRole('listitem')).toHaveText(['Home', 'Deals', 'Quick verdict'])
  const id = await seed(request, `P22 kpi ${Math.random().toString(36).slice(2, 8)}`)
  for (const width of [1280, 320]) {
    await page.setViewportSize({ width, height: 900 })
    await page.goto(`/app/deals/${id}/analysis`)
    const value = page.getByTestId('value-total_cash_required')
    await expect(value).toHaveText(/^\$[\d,]+\.\d{2}$/)
    expect(await value.evaluate((el) => getComputedStyle(el).whiteSpace)).toBe('nowrap')
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
  }
})
