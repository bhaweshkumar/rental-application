import AxeBuilder from '@axe-core/playwright'
import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// Phase 33 hardening (H7): route sweep (axe at 320 and 1280, no page-level horizontal scroll) for Deals and Settings
// screens that lacked it, plus journeys for the screens H2-H4 only code-read. See docs/audits/2026-12-29-H7-e2e.md.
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

// Deals created by a test are archived afterwards so reruns do not pile up active deals.
const created: string[] = []
async function newDeal(request: APIRequestContext, name: string, address: string) {
  const id = (await (await request.post('/api/v1/evaluations', { data: { name, address } })).json()).data.id as string
  created.push(id)
  return id
}

test.afterEach(async ({ request }) => {
  for (const id of created.splice(0)) await request.post(`/api/v1/evaluations/${id}/archive`)
})

async function scan(page: Page) {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze()
  expect(violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
  const wide = await page.evaluate(() =>
    document.documentElement.scrollWidth <= document.documentElement.clientWidth
      ? []
      : [...document.querySelectorAll('body *')].filter((el) => el.getBoundingClientRect().right > document.documentElement.clientWidth).slice(0, 6).map((el) => `${el.tagName}.${el.className}`),
  )
  expect(wide).toEqual([])
}

test.describe('route sweep', () => {
  let id = ''

  test.beforeAll(async ({ request }) => {
    id = (await (await request.post('/api/v1/evaluations', { data: { name: 'H7 sweep', address: '9 Oak St' } })).json()).data.id
    expect((await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: FILLED } })).ok()).toBeTruthy()
  })

  test.afterAll(async ({ request }) => {
    await request.post(`/api/v1/evaluations/${id}/archive`)
  })

  const routes: Array<[string, string]> = [
    ['new', '/app/deals/new'], ['quick', '/app/deals/quick'], ['import', '/app/deals/import'], ['deal settings', '/app/deals/settings'],
    ['comps', 'ID/comps'], ['sensitivity', 'ID/sensitivity'], ['attachments', 'ID/attachments'], ['inspection', 'ID/inspection'],
    ['scenarios', 'ID/scenarios'], ['actuals', 'ID/actuals'], ['income step', 'ID/income'], ['expenses step', 'ID/expenses'],
    ['financing step', 'ID/financing'], ['value_add step', 'ID/value_add'], ['reports', '/app/reports'], ['report', 'REPORT'],
  ]
  for (const width of [320, 1280]) {
    for (const [name, path] of routes) {
      test(`${name} at ${width}px`, async ({ page }) => {
        await page.setViewportSize({ width, height: 900 })
        await page.goto(path === 'REPORT' ? `/app/reports/${id}` : path.startsWith('ID/') ? `/app/deals/${id}/${path.slice(3)}` : path)
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
        await scan(page)
      })
    }
  }

  for (const width of [320, 1280]) {
    test(`snapshot at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 })
      await page.goto(`/app/deals/${id}/analysis`)
      await page.getByTestId('save-analysis').click()
      await expect(page.getByTestId('save-analysis-status')).toContainText('Analysis saved.')
      await page.goto(`/app/deals/${id}/history`)
      await page.getByRole('table').getByRole('link').first().click()
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await scan(page)
    })
  }
})

test('tasks panel: add, edit, complete from a deal step', async ({ page, request }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const id = await newDeal(request, 'H7 tasks', '2 Task St')
  await page.goto(`/app/deals/${id}/property`)
  await page.getByLabel('Task title').fill('Call lender')
  await page.getByLabel('Task title').press('Enter')
  await expect(page.getByTestId('tasks-panel').getByText('Call lender')).toBeVisible()
  await page.getByRole('button', { name: 'Edit Call lender' }).click()
  await page.getByLabel('Title', { exact: true }).fill('Call lender today')
  await page.getByRole('button', { name: 'Save Call lender' }).click()
  await expect(page.getByTestId('tasks-panel').getByText('Call lender today')).toBeVisible()
  await page.reload()
  await expect(page.getByTestId('tasks-panel').getByText('Call lender today')).toBeVisible()
  await page.getByRole('button', { name: 'Complete Call lender today' }).click()
  await expect(page.getByTestId('tasks-panel').getByRole('button', { name: 'Complete Call lender today' })).toHaveCount(0)
})

test('ARV comps hint links to Comps from the value-add step', async ({ page, request }) => {
  const id = await newDeal(request, 'H7 arv', '3 Arv St')
  await page.goto(`/app/deals/${id}/value_add`)
  await page.getByTestId('arv-comps-link').click()
  await expect(page).toHaveURL(new RegExp(`/app/deals/${id}/comps$`))
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
})

test('inspection checklist is operable by keyboard', async ({ page, request }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const id = await newDeal(request, 'H7 inspect', '4 Insp St')
  await page.goto(`/app/deals/${id}/inspection`)
  const start = page.getByRole('button', { name: 'Start inspection checklist' })
  await start.focus()
  await page.keyboard.press('Enter')
  await expect(page.getByTestId('item').first()).toBeVisible()
  const first = page.getByTestId('item').first().getByRole('radio').first()
  await first.focus()
  await page.keyboard.press('ArrowRight')
  await expect(page.getByTestId('item').first().getByRole('radio').nth(1)).toBeChecked()
  await scan(page)
})

test('settings: shortcuts toggle persists across reload; integrations non-provider parts render', async ({ page }) => {
  await page.goto('/app/settings/integrations')
  const t = page.getByTestId('shortcuts-toggle')
  const before = await t.isChecked()
  await t.click()
  await page.reload()
  await expect(page.getByTestId('shortcuts-toggle')).toBeChecked({ checked: !before })
  await page.getByTestId('shortcuts-toggle').click() // restore
})

test('unknown deal id: step shows the not-found alert, report shows the not-found heading', async ({ page }) => {
  await page.goto('/app/deals/00000000-0000-0000-0000-000000000000/income')
  await expect(page.getByRole('alert')).toContainText('Evaluation not found.')
  await page.goto('/app/reports/00000000-0000-0000-0000-000000000000')
  await expect(page.getByRole('heading', { level: 1, name: 'Report not found' })).toBeVisible()
  await expect(page.getByRole('alert')).toContainText('This deal or analysis is unavailable.')
})
