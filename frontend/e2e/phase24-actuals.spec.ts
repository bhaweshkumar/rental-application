import AxeBuilder from '@axe-core/playwright'
import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// Phase 24 estimated vs actual: add a month through the UI, see the backend's variance, and axe the screen.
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

async function seedSaved(request: APIRequestContext) {
  const res = await request.post('/api/v1/evaluations', { data: { name: `Act ${Math.random().toString(36).slice(2, 8)}`, address: '1 Oak St' } })
  const id = (await res.json()).data.id as string
  const put = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: FILLED } })
  expect(put.ok()).toBeTruthy()
  const rev = (await put.json()).data.revision as number
  const save = await request.post(`/api/v1/evaluations/${id}/analyses`, { data: { expected_revision: rev, operation_id: crypto.randomUUID() } })
  expect(save.ok()).toBeTruthy()
  return id
}

async function scan(page: Page) {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze()
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
}

test('add a partial month, see variance from the backend, then delete it', async ({ page, request }) => {
  const id = await seedSaved(request)
  await page.goto(`/app/deals/${id}/history`)
  await page.getByRole('link', { name: 'Actuals' }).click()
  await expect(page).toHaveURL(new RegExp(`/app/deals/${id}/actuals$`))
  await expect(page.getByTestId('actuals-empty')).toBeVisible()

  await page.getByLabel('Month', { exact: true }).fill('2026-11')
  await page.getByLabel('Rent collected').fill('2300')
  await page.getByLabel('HOA').fill('0')
  await page.getByRole('button', { name: 'Save month' }).click()

  const rowMonth = page.getByTestId('month-2026-11')
  await expect(rowMonth).toBeVisible()
  await expect(page.getByTestId('actuals-baseline')).toContainText('Compared with analysis revision')
  await expect(rowMonth).toContainText('Partial')
  const rent = page.getByRole('row', { name: /^Rent collected/ })
  await expect(rent).toContainText('$2,300.00')
  await expect(rent).toContainText('$2,256.00') // 2400 x (1 - 6%), computed by the backend
  await expect(rent).toContainText('$44.00 (Favorable)')
  await expect(page.getByRole('row', { name: /^Utilities/ })).toContainText('Not recorded')
  await expect(page.getByRole('row', { name: /^HOA/ })).toContainText('$0.00')

  await scan(page)

  await page.getByRole('button', { name: 'Delete 2026-11' }).click()
  await expect(page.getByTestId('actuals-empty')).toBeVisible()
})

for (const width of [320, 1280]) {
  test(`actuals screen with a month at ${width}px passes axe and does not overflow`, async ({ page, request }) => {
    const id = await seedSaved(request)
    const put = await request.put(`/api/v1/evaluations/${id}/actuals/2026-10`, { data: { expected_revision: 0, rent: 2250, property_taxes: 260 } })
    expect(put.ok()).toBeTruthy()
    await page.setViewportSize({ width, height: 900 })
    await page.goto(`/app/deals/${id}/actuals`)
    await expect(page.getByTestId('month-2026-10')).toBeVisible()
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await scan(page)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
  })
}
