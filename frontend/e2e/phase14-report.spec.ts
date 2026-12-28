import AxeBuilder from '@axe-core/playwright'
import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// Phase 14 print report (docs/specs/phase-14-print-report-view-spec.md, REQ-1501 to REQ-1505).
// Print layout itself (REQ-1504 M checks) is verified by hand in the browser print preview.
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']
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

async function seed(request: APIRequestContext, name: string, save: boolean) {
  const created = await request.post('/api/v1/evaluations', { data: { name, address: '1 Oak St' } })
  const id = (await created.json()).data.id as string
  const put = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: FILLED } })
  const revision = (await put.json()).data.revision as number
  if (save) {
    const r = await request.post(`/api/v1/evaluations/${id}/analyses`, { data: { expected_revision: revision, operation_id: crypto.randomUUID() } })
    expect(r.ok()).toBeTruthy()
  }
  return id
}

async function scan(page: Page) {
  await page.emulateMedia({ reducedMotion: 'reduce' }) // as a11y.spec.ts: avoids mid-transition contrast samples
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze()
  expect(violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
}

test('Reports: picker to report, Print button calls window.print', async ({ page, request }) => {
  const t = tag()
  const id = await seed(request, `Report ${t}`, true)
  await seed(request, `Bare ${t}`, false)
  await page.addInitScript(() => { (window as unknown as { __prints: number }).__prints = 0; window.print = () => { (window as unknown as { __prints: number }).__prints++ } })
  await page.goto('/app')
  const nav = page.getByRole('navigation', { name: 'Primary' })
  await nav.getByRole('link', { name: 'Reports' }).click()
  await expect(nav.getByRole('link', { name: 'Reports' })).toHaveAttribute('aria-current', 'page')
  await expect(page.getByRole('row').filter({ hasText: `Bare ${t}` })).toContainText('No analysis yet')
  await expect(page.getByRole('row').filter({ hasText: `Bare ${t}` }).getByRole('link')).toHaveCount(0)
  await page.getByRole('row').filter({ hasText: `Report ${t}` }).getByRole('link', { name: /Open report/ }).click()
  await expect(page).toHaveURL(new RegExp(`/app/reports/${id}$`))
  await expect(page.getByRole('heading', { level: 1 })).toContainText(`Report ${t}`)
  await expect(page.getByTestId('report-kpis')).toContainText('Monthly cash flow')
  await expect(page.getByTestId('report-disclaimer')).toContainText('not legal, tax, or investment advice')
  await page.getByTestId('print-btn').click()
  expect(await page.evaluate(() => (window as unknown as { __prints: number }).__prints)).toBe(1)
})

test('Report: unknown deal shows not found', async ({ page }) => {
  await page.goto('/app/reports/no-such-deal')
  await expect(page.getByRole('alert')).toContainText('unavailable')
})

test.describe('axe (REQ-1505)', () => {
  for (const [label, size] of [['1280px', { width: 1280, height: 900 }], ['320px', { width: 320, height: 800 }]] as const) {
    test(`picker and report at ${label}`, async ({ page, request }) => {
      const id = await seed(request, `A11y report ${tag()}`, true)
      await page.setViewportSize(size)
      await page.goto('/app/reports')
      await expect(page.getByRole('heading', { level: 1, name: 'Reports' })).toBeVisible()
      await scan(page)
      await page.goto(`/app/reports/${id}`)
      await expect(page.getByTestId('report-kpis')).toBeVisible()
      await scan(page)
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
    })
  }
})
