import AxeBuilder from '@axe-core/playwright'
import { expect, test, type APIRequestContext } from '@playwright/test'

// Slice 2 decision loop, end to end. Expected values come from the backend fixture, not from Vue.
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
  const res = await request.post('/api/v1/evaluations', { data: { name: `DL ${Math.random().toString(36).slice(2, 8)}`, address: '1 Oak St' } })
  expect(res.ok()).toBeTruthy()
  const id = (await res.json()).data.id as string
  if (fill) {
    const put = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: FILLED } })
    expect(put.ok()).toBeTruthy()
  }
  return id
}

test('incomplete evaluation blocks pursue with a reason and links to the missing step', async ({ page, request }) => {
  const id = await seed(request, false)
  await page.goto(`/app/deals/${id}/decision`)
  await expect(page.getByTestId('decision-status')).toContainText('Needs review')
  await expect(page.getByTestId('decide-pursue')).toHaveAttribute('aria-disabled', 'true')
  await expect(page.locator('#why-pursue')).toContainText('Fill in the missing fields first')
  await expect(page.locator('section[aria-labelledby="missing-h"] a').first()).toHaveAttribute('href', `/app/deals/${id}/property`)
})

test('save analysis, record pursue, then an edit marks history outdated and the snapshot stays read-only', async ({ page, request }) => {
  const id = await seed(request, true)

  await page.goto(`/app/deals/${id}/analysis`)
  await page.getByTestId('save-analysis').click()
  await expect(page.getByTestId('save-analysis-status')).toContainText('Analysis saved.')

  await page.goto(`/app/deals/${id}/decision`)
  await expect(page.getByTestId('decide-pursue')).not.toHaveAttribute('aria-disabled', 'true')
  await page.getByTestId('decide-pursue').click()
  await expect(page.getByTestId('decision-message')).toContainText('Recorded: pursue.')

  // Editing an input bumps the revision through the normal PUT path.
  const put = await request.put(`/api/v1/evaluations/${id}`, {
    data: { expected_revision: 2, inputs: { income: { monthly_rent: 2600 } } },
  })
  expect(put.ok()).toBeTruthy()

  await page.goto(`/app/deals/${id}/history`)
  await expect(page.getByText('Saved analysis')).toBeVisible()
  await expect(page.getByText('Outdated: inputs changed since this record was made').first()).toBeVisible()

  await page.getByRole('link', { name: 'Saved analysis' }).click()
  await expect(page.getByText('This record is read-only')).toBeVisible()
  await expect(page.locator('input, textarea')).toHaveCount(0)
})

test('decision, history, and activity pages have no axe violations', async ({ page, request }) => {
  // Reduced motion: a button enabling after an async load fades its color, and axe samples mid-fade.
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const id = await seed(request, true)
  for (const path of [`/app/deals/${id}/decision`, `/app/deals/${id}/history`, `/app/deals/${id}/activity`]) {
    await page.goto(path)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze()
    expect(violations.map((v) => v.id)).toEqual([])
  }
})
