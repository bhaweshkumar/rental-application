import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

// Phase 28 scenarios and financing extras (docs/specs/phase-28-scenarios-and-financing-extras-spec.md).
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
  const res = await request.post('/api/v1/evaluations', { data: { name: `P28 ${Math.random().toString(36).slice(2, 8)}`, address: '1 Oak St' } })
  const id = (await res.json()).data.id as string
  expect((await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: FILLED } })).ok()).toBeTruthy()
  return id
}

test('Scenarios: add, compare against base, edit and delete with confirmation', async ({ page, request }) => {
  const id = await seed(request)
  await page.goto(`/app/deals/${id}/property`)
  await page.getByRole('link', { name: 'Scenarios' }).click()
  await expect(page).toHaveURL(new RegExp(`/app/deals/${id}/scenarios$`))
  await expect(page.getByText('Scenarios are estimates for decision support. Decisions stay on the base case.')).toBeVisible()

  await page.getByTestId('scenario-name').fill('Rate 6')
  await page.getByTestId('override-interest_rate_pct').fill('6')
  await page.getByRole('button', { name: 'Add scenario' }).click()
  const grid = page.getByRole('region', { name: 'Scenario comparison scroll area' })
  await expect(grid.getByRole('columnheader', { name: 'Rate 6' })).toBeVisible()
  await expect(grid.getByText(/vs base/).first()).toBeVisible()
  await expect(grid.getByText(/^(Meets target|Misses target)$/).first()).toBeVisible()
  await expect(page.getByRole('button', { name: /decision|snapshot|save analysis/i })).toHaveCount(0)

  await page.getByRole('button', { name: 'Edit Rate 6' }).click()
  await page.getByTestId('override-interest_rate_pct').fill('5.5')
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.getByTestId('scenario-form')).toContainText('New scenario')

  await page.getByRole('button', { name: 'Delete Rate 6' }).click()
  await page.getByRole('button', { name: 'Confirm delete Rate 6' }).click()
  await expect(grid.getByRole('columnheader', { name: 'Rate 6' })).toHaveCount(0)
})

test('Sensitivity: save a one-way row as a scenario', async ({ page, request }) => {
  const id = await seed(request)
  await page.goto(`/app/deals/${id}/sensitivity`)
  await page.getByTestId('sens-second').selectOption('')
  await page.getByRole('button', { name: 'Run sensitivity' }).click()
  await page.getByTestId('save-scenario').first().click()
  await expect(page.getByTestId('sens-saved')).toContainText('Saved scenario')
  await page.getByRole('link', { name: 'Open Scenarios' }).click()
  await expect(page).toHaveURL(new RegExp(`/app/deals/${id}/scenarios$`))
  await expect(page.getByRole('list', { name: 'Saved scenarios' }).getByRole('listitem')).toHaveCount(1)
})

test('Financing extras: blank is not set, 0 is kept, and results show only set extras', async ({ page, request }) => {
  const id = await seed(request)
  await page.goto(`/app/deals/${id}/financing`)
  await page.locator('#f-financing-capex_reserve_pct').fill('5')
  await page.locator('#f-financing-capex_reserve_pct').blur()
  await page.locator('#f-financing-pmi_rate_pct').fill('0')
  await page.locator('#f-financing-pmi_rate_pct').blur()
  await expect(page.getByText(/Saved/).first()).toBeVisible()
  await page.reload()
  await expect(page.locator('#f-financing-capex_reserve_pct')).toHaveValue('5')
  await expect(page.locator('#f-financing-pmi_rate_pct')).toHaveValue('0')
  await expect(page.locator('#f-financing-points_pct')).toHaveValue('')
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('extra-capex_reserve_monthly')).toContainText('$')
  await expect(page.getByTestId('extra-points_cost')).toHaveCount(0)
})

test('Scenarios: axe scan, and the table scrolls inside its wrapper at 320px', async ({ page, request }) => {
  const id = await seed(request)
  await request.post(`/api/v1/evaluations/${id}/scenarios`, { data: { name: 'Rent up', overrides: { monthly_rent: 2600 } } })
  await page.setViewportSize({ width: 320, height: 800 })
  await page.goto(`/app/deals/${id}/scenarios`)
  await expect(page.getByTestId('scenario-cell').first()).toBeVisible()
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze()
  expect(violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
  const wrap = await page.getByRole('region', { name: 'Scenario comparison scroll area' }).evaluate((el) => ({
    scrolls: el.scrollWidth > el.clientWidth, right: el.getBoundingClientRect().right,
  }))
  expect(wrap.scrolls).toBe(true)
  expect(wrap.right).toBeLessThanOrEqual(320)
})
