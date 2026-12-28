import { expect, test, type APIRequestContext } from '@playwright/test'

// Phase 11 Short-term rental journey (REQ-1201 to REQ-1211). Expected figures come from the spec worked example,
// computed by the backend; Vue only displays them. The owner runs this spec with the servers stopped.
const WORKED = {
  purchase_price: 300000,
  property: { state: 'Texas' },
  financing: { purchase_mode: 'cash', closing_costs_pct: 3 },
  str: {
    adr: 200, occupancy_pct: 65, avg_stay_nights: 3, cleaning_cost_per_turn: 80, platform_fee_pct: 3, management_pct: 20, str_tax_pct: 8,
    monthly_supplies: 150, monthly_utilities: 300, monthly_insurance: 200, monthly_property_taxes: 350, monthly_hoa: 0, monthly_software: 40,
    monthly_other_fixed: 0, furnishing_cost: 25000,
  },
}

async function seedStr(request: APIRequestContext, fill: boolean) {
  const res = await request.post('/api/v1/evaluations', { data: { name: `STR ${Math.random().toString(36).slice(2, 8)}`, address: '9 Elm St', strategy: 'str' } })
  expect(res.ok()).toBeTruthy()
  const id = (await res.json()).data.id as string
  if (fill) expect((await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: WORKED } })).ok()).toBeTruthy()
  return id
}

test('New analysis offers Short-term rental and opens the STR step list', async ({ page }) => {
  await page.goto('/app/deals/new')
  await page.getByRole('radio', { name: 'Short-term rental' }).click()
  await page.getByLabel('Evaluation name').fill('STR journey')
  await page.getByLabel('Property address').fill('9 Elm St')
  await page.getByRole('button', { name: 'Start evaluation' }).click()
  await expect(page).toHaveURL(/\/app\/deals\/[^/]+\/property$/)
  const nav = page.getByRole('navigation', { name: 'Evaluation steps' })
  await expect(nav.locator('.progress').getByRole('button')).toHaveText([/Property/, /Financing/, /STR plan/, /Analysis/, /Decision/])
  await expect(page.getByTestId('header-strategy')).toHaveText('Short-term rental')
  await expect(page.getByLabel('Rent-ready repairs')).toHaveCount(0)
})

test('worked example: Analysis shows the server figures and Pursue is recorded', async ({ page, request }) => {
  const id = await seedStr(request, true)
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('value-str_monthly_cash_flow')).toHaveText('$1,161.15')
  await expect(page.getByTestId('value-str_revenue')).toHaveText('$47,450.00')
  await expect(page.getByTestId('value-str_break_even')).toHaveText('30.71%')
  await expect(page.getByTestId('value-str_cash_on_cash')).toHaveText('4.17%')
  await expect(page.getByTestId('value-str_cap_rate')).toHaveText('4.64%')
  await expect(page.getByTestId('value-str_dscr')).toHaveText('Not applicable')
  await expect(page.getByTestId('verdict-status')).toContainText('Meets criteria')
  await page.getByTestId('save-analysis').click()
  await expect(page.getByTestId('save-analysis-status')).toContainText('Analysis saved.')

  await page.goto(`/app/deals/${id}/decision`)
  await page.getByTestId('decide-pursue').click()
  await expect(page.getByTestId('decision-message')).toContainText('Recorded: pursue.')
})

test('the STR plan saves a typed ADR and a month cell, and keeps both after reload', async ({ page, request }) => {
  const id = await seedStr(request, false)
  await page.goto(`/app/deals/${id}/str`)
  await page.getByLabel('Average daily rate (ADR)', { exact: false }).first().fill('200')
  await page.getByLabel('Average daily rate (ADR)', { exact: false }).first().blur()
  await expect(page.locator('.save-status').filter({ hasText: /^\s*Saved(\s+at\b.*)?\s*$/ })).toBeVisible()
  await page.getByTestId('str-months-toggle').click()
  await page.getByLabel('July Occupancy (percent)').fill('95')
  await page.getByLabel('July Occupancy (percent)').blur()
  await expect(page.locator('.save-status').filter({ hasText: /^\s*Saved(\s+at\b.*)?\s*$/ })).toBeVisible()
  await page.reload()
  await expect(page.getByTestId('str-months')).toBeVisible()
  await expect(page.getByLabel('July Occupancy (percent)')).toHaveValue('95')
})

test('an incomplete STR blocks Pursue and links to the STR steps', async ({ page, request }) => {
  const id = await seedStr(request, false)
  await page.goto(`/app/deals/${id}/decision`)
  await expect(page.getByTestId('decide-pursue')).toHaveAttribute('aria-disabled', 'true')
  await expect(page.locator('section[aria-labelledby="missing-h"]')).toContainText('STR plan')
})

test('deep links to steps the strategy lacks redirect with the history entry replaced', async ({ page, request }) => {
  const id = await seedStr(request, false)
  await page.goto('/app')
  await page.goto(`/app/deals/${id}/income`)
  await expect(page).toHaveURL(new RegExp(`/app/deals/${id}/property$`))
  await page.goBack() // the redirect replaced the entry, so back leaves the deal
  await expect(page).toHaveURL(/\/app$/)

  const ltr = await request.post('/api/v1/evaluations', { data: { name: 'LTR deep link', address: '1 Oak St' } })
  const ltrId = (await ltr.json()).data.id as string
  await page.goto(`/app/deals/${ltrId}/str`)
  await expect(page).toHaveURL(new RegExp(`/app/deals/${ltrId}/property$`))
})

test('Change strategy from STR to LTR keeps inputs, outdates the snapshot and keeps it readable', async ({ page, request }) => {
  const id = await seedStr(request, true)
  await page.goto(`/app/deals/${id}/analysis`)
  await page.getByTestId('save-analysis').click()
  await expect(page.getByTestId('save-analysis-status')).toContainText('Analysis saved.')

  await page.getByTestId('change-strategy').focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('dialog', { name: 'Change strategy' })).toContainText('All inputs are kept')
  await page.getByRole('radio', { name: 'Long-term rental' }).check()
  await page.keyboard.press('Tab')
  await page.getByTestId('change-strategy-confirm').click()
  await expect(page.getByTestId('header-strategy')).toHaveText('Long-term rental')

  const detail = await (await request.get(`/api/v1/evaluations/${id}`)).json()
  expect(detail.data.inputs.str.adr).toBe(200)

  await page.goto(`/app/deals/${id}/history`)
  await expect(page.getByText('Outdated: inputs changed since this record was made').first()).toBeVisible()
  await page.getByRole('link', { name: 'Saved analysis' }).click()
  await expect(page.getByTestId('str-figures')).toContainText('Monthly cash flow: $1,161.15')
})

test('Deals shows the Short-term rental label and Compare excludes STR rows', async ({ page, request }) => {
  await seedStr(request, false)
  await page.goto('/app/deals')
  await expect(page.getByTestId('strategy-label').filter({ hasText: 'Short-term rental' }).first()).toBeVisible()
  await page.goto('/app/deals/compare')
  await expect(page.getByTestId('not-ltr').first()).toHaveText('Compare supports long-term rentals only.')
})
