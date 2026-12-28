import AxeBuilder from '@axe-core/playwright'
import { expect, test, type APIRequestContext } from '@playwright/test'

// Slice 2 accessibility: axe on blocked/empty decision states, and keyboard-only save, decide, history, snapshot.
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

const WCAG_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']

async function seed(request: APIRequestContext, fill: boolean) {
  const res = await request.post('/api/v1/evaluations', { data: { name: `A11y ${Math.random().toString(36).slice(2, 8)}`, address: '2 Pine St' } })
  expect(res.ok()).toBeTruthy()
  const id = (await res.json()).data.id as string
  if (fill) {
    const put = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: FILLED } })
    expect(put.ok()).toBeTruthy()
  }
  return id
}

test('blocked decision page (incomplete inputs) has no axe violations', async ({ page, request }) => {
  const id = await seed(request, false)
  await page.goto(`/app/deals/${id}/decision`)
  await expect(page.getByTestId('decide-pursue')).toHaveAttribute('aria-disabled', 'true')
  const { violations } = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze()
  expect(violations.map((v) => v.id)).toEqual([])
})

test('keyboard only: save analysis, record pursue, open history and the saved snapshot', async ({ page, request }) => {
  const id = await seed(request, true)

  await page.goto(`/app/deals/${id}/analysis`)
  const save = page.getByTestId('save-analysis')
  await save.focus()
  await expect(save).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByTestId('save-analysis-status')).toContainText('Analysis saved.')

  await page.goto(`/app/deals/${id}/decision`)
  const pursue = page.getByTestId('decide-pursue')
  await pursue.focus()
  await expect(pursue).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByTestId('decision-message')).toContainText('Recorded: pursue.')

  await page.goto(`/app/deals/${id}/history`)
  const snapshotLink = page.getByRole('link', { name: 'Saved analysis' })
  await snapshotLink.focus()
  await expect(snapshotLink).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByText('This record is read-only')).toBeVisible()
})
