import { expect, test, type APIRequestContext } from '@playwright/test'

// Phase 9 Wholesale journey (REQ-1001 to REQ-1011). Expected figures come from the spec worked example,
// computed by the backend; Vue only displays them. The owner runs this spec with the servers stopped.
const WORKED = {
  purchase_price: 150000,
  value_add: { arv: 300000 },
  wholesale: { repair_estimate: 40000, assignment_fee: 12000, marketing_cost: 500, closing_costs: 1000 },
}

async function seedWholesale(request: APIRequestContext, fill: boolean) {
  const res = await request.post('/api/v1/evaluations', { data: { name: `Wholesale ${Math.random().toString(36).slice(2, 8)}`, address: '9 Elm St', strategy: 'wholesale' } })
  expect(res.ok()).toBeTruthy()
  const id = (await res.json()).data.id as string
  if (fill) expect((await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: WORKED } })).ok()).toBeTruthy()
  return id
}

test('New analysis offers Wholesale and opens the Wholesale step list', async ({ page }) => {
  await page.goto('/app/deals/new')
  await page.getByRole('radio', { name: 'Wholesale' }).click()
  await page.getByLabel('Evaluation name').fill('Wholesale journey')
  await page.getByLabel('Property address').fill('9 Elm St')
  await page.getByRole('button', { name: 'Start evaluation' }).click()
  await expect(page).toHaveURL(/\/app\/deals\/[^/]+\/property$/)
  const nav = page.getByRole('navigation', { name: 'Evaluation steps' })
  await expect(nav.locator('.progress').getByRole('button')).toHaveText([/Property/, /Wholesale plan/, /Analysis/, /Decision/])
  await expect(page.getByTestId('header-strategy')).toHaveText('Wholesale')
})

test('worked example: Analysis shows the server figures and Pursue is recorded', async ({ page, request }) => {
  const id = await seedWholesale(request, true)
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('value-wh_assignment_fee')).toHaveText('$12,000.00')
  await expect(page.getByTestId('value-wh_end_buyer_mao')).toHaveText('$170,000.00')
  await expect(page.getByTestId('value-wh_spread')).toHaveText('$20,000.00')
  await expect(page.getByTestId('value-wh_net_profit')).toHaveText('$10,500.00')
  await expect(page.getByTestId('value-wh_end_buyer_profit')).toHaveText('$98,000.00')
  await expect(page.getByTestId('verdict-status')).toContainText('Meets criteria')
  await page.getByTestId('save-analysis').click()
  await expect(page.getByTestId('save-analysis-status')).toContainText('Analysis saved.')

  await page.goto(`/app/deals/${id}/decision`)
  await page.getByTestId('decide-pursue').click()
  await expect(page.getByTestId('decision-message')).toContainText('Recorded: pursue.')
})

test('the Wholesale plan step saves a typed fee and keeps it after reload', async ({ page, request }) => {
  const id = await seedWholesale(request, false)
  await page.goto(`/app/deals/${id}/wholesale`)
  await page.getByLabel('Assignment fee').fill('12000')
  await page.getByLabel('Assignment fee').blur()
  await expect(page.locator('.save-status').filter({ hasText: /^\s*Saved(\s+at\b.*)?\s*$/ })).toBeVisible()
  await page.reload()
  await expect(page.getByLabel('Assignment fee')).toHaveValue('12000')
})

test('an incomplete Wholesale blocks Pursue and links to the Wholesale steps', async ({ page, request }) => {
  const id = await seedWholesale(request, false)
  await page.goto(`/app/deals/${id}/decision`)
  await expect(page.getByTestId('decide-pursue')).toHaveAttribute('aria-disabled', 'true')
  await expect(page.locator('section[aria-labelledby="missing-h"]')).toContainText('Wholesale plan')
})

test('deep links to steps the strategy lacks redirect with the history entry replaced', async ({ page, request }) => {
  const id = await seedWholesale(request, false)
  await page.goto('/app')
  await page.goto(`/app/deals/${id}/financing`)
  await expect(page).toHaveURL(new RegExp(`/app/deals/${id}/property$`))
  await page.goBack() // the redirect replaced the entry, so back leaves the deal
  await expect(page).toHaveURL(/\/app$/)

  const ltr = await request.post('/api/v1/evaluations', { data: { name: 'LTR deep link', address: '1 Oak St' } })
  const ltrId = (await ltr.json()).data.id as string
  await page.goto(`/app/deals/${ltrId}/wholesale`)
  await expect(page).toHaveURL(new RegExp(`/app/deals/${ltrId}/property$`))
})

test('ARV entered on the Wholesale plan shows on the Flip step after Change strategy', async ({ page, request }) => {
  const id = await seedWholesale(request, true)
  await page.goto(`/app/deals/${id}/analysis`)
  await page.getByTestId('save-analysis').click()
  await expect(page.getByTestId('save-analysis-status')).toContainText('Analysis saved.')

  await page.getByTestId('change-strategy').focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('dialog', { name: 'Change strategy' })).toContainText('All inputs are kept')
  await page.getByRole('radio', { name: 'Flip' }).check()
  await page.keyboard.press('Tab')
  await page.getByTestId('change-strategy-confirm').click()
  await expect(page.getByTestId('header-strategy')).toHaveText('Flip')

  await page.goto(`/app/deals/${id}/value_add`)
  await expect(page.getByLabel('After-repair value (ARV)')).toHaveValue('300000')
  const detail = await (await request.get(`/api/v1/evaluations/${id}`)).json()
  expect(detail.data.inputs.wholesale.assignment_fee).toBe(12000)

  await page.goto(`/app/deals/${id}/history`)
  await expect(page.getByText('Outdated: inputs changed since this record was made').first()).toBeVisible()
  await page.getByRole('link', { name: 'Saved analysis' }).click()
  await expect(page.getByTestId('wholesale-figures')).toContainText('Net wholesale profit: $10,500.00')
})

test('Deals shows the Wholesale label and Compare excludes Wholesale rows', async ({ page, request }) => {
  await seedWholesale(request, false)
  await page.goto('/app/deals')
  await expect(page.getByTestId('strategy-label').filter({ hasText: 'Wholesale' }).first()).toBeVisible()
  await page.goto('/app/deals/compare')
  await expect(page.getByTestId('not-ltr').first()).toHaveText('Compare supports long-term rentals only.')
})
