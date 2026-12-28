import { expect, test, type APIRequestContext } from '@playwright/test'

// Phase 8 Flip journey (REQ-901 to REQ-912). Expected figures come from the spec worked example,
// computed by the backend; Vue only displays them. The owner runs this spec with the servers stopped.
const WORKED = {
  property: { state: 'Texas', sq_ft: 1500 },
  purchase_price: 200000,
  financing: { purchase_mode: 'financed', closing_costs_pct: 3 },
  value_add: { rehab_rate_per_sqft: 30, contingency_pct: 10, arv: 330000 },
  flip: { hold_months: 6, monthly_holding_costs: 1500, selling_costs_pct: 8, loan_mode: 'LTV %', loan_ltv_pct: 80, loan_rate_pct: 12, points_pct: 2 },
}

async function seedFlip(request: APIRequestContext, fill: boolean) {
  const res = await request.post('/api/v1/evaluations', { data: { name: `Flip ${Math.random().toString(36).slice(2, 8)}`, address: '9 Elm St', strategy: 'flip' } })
  expect(res.ok()).toBeTruthy()
  const id = (await res.json()).data.id as string
  if (fill) expect((await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: WORKED } })).ok()).toBeTruthy()
  return id
}

test('New analysis offers Flip and opens the Flip step list', async ({ page }) => {
  await page.goto('/app/deals/new')
  await page.getByRole('radio', { name: 'Flip' }).click()
  await page.getByLabel('Evaluation name').fill('Flip journey')
  await page.getByLabel('Property address').fill('9 Elm St')
  await page.getByRole('button', { name: 'Start evaluation' }).click()
  await expect(page).toHaveURL(/\/app\/deals\/[^/]+\/property$/)
  const nav = page.getByRole('navigation', { name: 'Evaluation steps' })
  await expect(nav.locator('.progress').getByRole('button')).toHaveText([/Property/, /Purchase and loan/, /Rehab and ARV/, /Flip plan/, /Analysis/, /Decision/])
  await expect(page.getByTestId('header-strategy')).toHaveText('Flip')
})

test('worked example: Analysis shows the server figures and Pursue is recorded', async ({ page, request }) => {
  const id = await seedFlip(request, true)
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('value-flip_net_profit')).toHaveText('$26,300.00')
  await expect(page.getByTestId('value-flip_roi')).toHaveText('22.42%')
  await expect(page.getByTestId('value-flip_annualized_roi')).toHaveText('44.84%')
  await expect(page.getByTestId('value-flip_max_allowable_offer')).toHaveText('$181,500.00')
  await expect(page.getByTestId('value-flip_total_cash_needed')).toHaveText('$117,300.00')
  await expect(page.getByTestId('verdict-status')).toContainText('Near criteria')
  await page.getByTestId('save-analysis').click()
  await expect(page.getByTestId('save-analysis-status')).toContainText('Analysis saved.')

  await page.goto(`/app/deals/${id}/decision`)
  await page.getByTestId('decide-pursue').click()
  await expect(page.getByTestId('decision-message')).toContainText('Recorded: pursue.')
})

test('an incomplete Flip blocks Pursue and links to the Flip steps', async ({ page, request }) => {
  const id = await seedFlip(request, false)
  await page.goto(`/app/deals/${id}/decision`)
  await expect(page.getByTestId('decide-pursue')).toHaveAttribute('aria-disabled', 'true')
  await expect(page.locator('section[aria-labelledby="missing-h"]')).toContainText('Flip plan')
})

test('deep links to steps the strategy lacks redirect with the history entry replaced', async ({ page, request }) => {
  const flipId = await seedFlip(request, false)
  await page.goto('/app')
  await page.goto(`/app/deals/${flipId}/income`)
  await expect(page).toHaveURL(new RegExp(`/app/deals/${flipId}/property$`))
  await page.goBack() // the redirect replaced the entry, so back leaves the deal
  await expect(page).toHaveURL(/\/app$/)

  const ltr = await request.post('/api/v1/evaluations', { data: { name: 'LTR deep link', address: '1 Oak St' } })
  const ltrId = (await ltr.json()).data.id as string
  await page.goto(`/app/deals/${ltrId}/flip`)
  await expect(page).toHaveURL(new RegExp(`/app/deals/${ltrId}/property$`))
  await page.goto(`/app/deals/${ltrId}/nonsense`)
  await expect(page).toHaveURL(new RegExp(`/app/deals/${ltrId}/property$`))
})

test('Change strategy keeps inputs and marks the saved analysis outdated; it works from the keyboard', async ({ page, request }) => {
  const id = await seedFlip(request, true)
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
  await expect(page.getByTestId('change-strategy-status')).toContainText('Strategy changed to Long-term rental.')

  const detail = await (await request.get(`/api/v1/evaluations/${id}`)).json()
  expect(detail.data.inputs.flip.hold_months).toBe(6)
  expect(detail.data.inputs.value_add.arv).toBe(330000)

  await page.goto(`/app/deals/${id}/history`)
  await expect(page.getByText('Outdated: inputs changed since this record was made').first()).toBeVisible()
  await page.getByRole('link', { name: 'Saved analysis' }).click()
  await expect(page.getByTestId('flip-figures')).toContainText('Net profit: $26,300.00')
})

test('Deals shows the strategy label and Compare excludes Flip rows', async ({ page, request }) => {
  await seedFlip(request, false)
  await page.goto('/app/deals')
  await expect(page.getByTestId('strategy-label').filter({ hasText: 'Flip' }).first()).toBeVisible()
  await page.goto('/app/deals/compare')
  await expect(page.getByTestId('not-ltr').first()).toHaveText('Compare supports long-term rentals only.')
})
