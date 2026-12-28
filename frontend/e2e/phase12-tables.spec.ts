import { expect, test } from '@playwright/test'

// Phase 12 tables (docs/specs/phase-12-primevue-tables-spec.md, REQ-1302 to REQ-1306).
// Written but NOT executed in the authoring session: the owner's servers occupy :8000 and :5173, and
// Playwright reuses them. Run after stopping them: NODE_USE_SYSTEM_CA=1 npm run test:e2e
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
const tag = () => Math.random().toString(36).slice(2, 8)

test('Deals: search, sort by Evaluation, and keyboard-operable sort header', async ({ page, request }) => {
  const t = tag()
  const names = [`Zed ${t}`, `Amy ${t}`]
  for (const name of names) {
    expect((await request.post('/api/v1/evaluations', { data: { name, address: `1 Oak ${t}` } })).ok()).toBeTruthy()
  }
  await page.goto('/app/deals')
  const analysis = page.locator('[data-testid="section-analysis"]')
  await page.getByLabel('Search evaluations').fill(t)
  await expect(analysis.getByRole('row').filter({ hasText: t })).toHaveCount(2)

  const header = analysis.getByRole('columnheader', { name: /Evaluation/ })
  await header.focus()
  await page.keyboard.press('Enter')
  await expect(header).toHaveAttribute('aria-sort', 'ascending')
  await expect(analysis.getByRole('row').filter({ hasText: t }).first()).toContainText(`Amy ${t}`)
  await page.keyboard.press('Enter')
  await expect(header).toHaveAttribute('aria-sort', 'descending')
  await expect(analysis.getByRole('row').filter({ hasText: t }).first()).toContainText(`Zed ${t}`)

  await page.getByLabel('Search evaluations').fill(`no-such-${t}`)
  await expect(analysis).toContainText('No evaluations in Analysis.')
})

test('History and Activity: filter box and sortable date header appear once a record exists', async ({ page, request }) => {
  const res = await request.post('/api/v1/evaluations', { data: { name: `P12 ${tag()}`, address: '2 Oak St' } })
  const id = (await res.json()).data.id as string
  const put = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: FILLED } })
  expect(put.ok()).toBeTruthy()
  // Seed a record through the UI, as decision-loop.spec.ts does: an empty History shows its empty message, not the table.
  await page.goto(`/app/deals/${id}/analysis`)
  await page.getByTestId('save-analysis').click()
  await expect(page.getByTestId('save-analysis-status')).toContainText('Analysis saved.')

  await page.goto(`/app/deals/${id}/history`)
  await expect(page.getByLabel('Filter records')).toBeVisible()
  const created = page.getByRole('columnheader', { name: /Created/ })
  await expect(created).toHaveAttribute('aria-sort', 'descending')
  await created.focus()
  await page.keyboard.press('Enter')
  await expect(created).toHaveAttribute('aria-sort', 'ascending')
  await page.getByLabel('Filter records').fill('no-such-record')
  await expect(page.getByText('No records match the filter.')).toBeVisible()

  await page.goto(`/app/deals/${id}/activity`)
  await expect(page.getByLabel('Filter events')).toBeVisible()
  await expect(page.getByRole('columnheader', { name: /When/ })).toHaveAttribute('aria-sort', 'descending')
})
