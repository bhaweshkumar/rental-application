import { expect, test, type APIRequestContext } from '@playwright/test'

// Phase 18 Multifamily journey (REQ-1901 to REQ-1911). Expected figures come from the spec worked example,
// computed by the backend; Vue only displays them.
const WORKED = {
  purchase_price: 500000,
  property: { state: 'Texas' },
  financing: { purchase_mode: 'cash', closing_costs_pct: 2 },
  multifamily: {
    units: [{ label: '1BR', count: 2, monthly_rent: 1100 }, { label: '2BR', count: 2, monthly_rent: 1400 }],
    vacancy_pct: 5, other_monthly_income: 200, expense_method: 'ratio', expense_ratio_pct: 40,
  },
}

async function seed(request: APIRequestContext, fill: boolean) {
  const res = await request.post('/api/v1/evaluations', { data: { name: `MF ${Math.random().toString(36).slice(2, 8)}`, address: '9 Elm St', strategy: 'multifamily' } })
  expect(res.ok()).toBeTruthy()
  const id = (await res.json()).data.id as string
  if (fill) expect((await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: WORKED } })).ok()).toBeTruthy()
  return id
}

test('New analysis offers Multifamily and opens the Multifamily step list', async ({ page }) => {
  await page.goto('/app/deals/new')
  await page.getByRole('radio', { name: 'Multifamily' }).click()
  await page.getByLabel('Evaluation name').fill('MF journey')
  await page.getByLabel('Property address').fill('9 Elm St')
  await page.getByRole('button', { name: 'Start evaluation' }).click()
  await expect(page).toHaveURL(/\/app\/deals\/[^/]+\/property$/)
  const nav = page.getByRole('navigation', { name: 'Evaluation steps' })
  await expect(nav.locator('.progress').getByRole('button')).toHaveText([/Property/, /Financing/, /Unit mix/, /Analysis/, /Decision/])
  await expect(page.getByTestId('header-strategy')).toHaveText('Multifamily')
  await expect(page.getByLabel('Rent-ready repairs')).toHaveCount(0)
})

test('worked example: Analysis shows the server figures and Pursue is recorded', async ({ page, request }) => {
  const id = await seed(request, true)
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('value-mf_noi')).toHaveText('$35,640.00')
  await expect(page.getByTestId('value-mf_cap_rate')).toHaveText('7.13%')
  await expect(page.getByTestId('value-mf_cash_on_cash')).toHaveText('6.99%')
  await expect(page.getByTestId('value-mf_break_even')).toHaveText('38.08%')
  await expect(page.getByTestId('value-mf_noi_per_unit')).toHaveText('$8,910.00')
  await expect(page.getByTestId('value-mf_dscr')).toHaveText('Not applicable')
  await expect(page.getByTestId('verdict-status')).toContainText('Meets criteria')
  await page.getByTestId('save-analysis').click()
  await expect(page.getByTestId('save-analysis-status')).toContainText('Analysis saved.')

  await page.goto(`/app/deals/${id}/decision`)
  await page.getByTestId('decide-pursue').click()
  await expect(page.getByTestId('decision-message')).toContainText('Recorded: pursue.')
})

test('the unit mix table adds a row, saves it, keeps it after reload, and removes it by its row-scoped name', async ({ page, request }) => {
  const id = await seed(request, false)
  await page.goto(`/app/deals/${id}/multifamily`)
  await page.getByTestId('mf-add-row').click()
  await page.getByLabel('Unit type 1 Number of units').fill('3')
  await page.getByLabel('Unit type 1 Rent per unit per month (US dollars)').fill('900')
  await page.getByLabel('Unit type 1 Rent per unit per month (US dollars)').blur()
  await expect(page.locator('.save-status').filter({ hasText: /^\s*Saved(\s+at\b.*)?\s*$/ })).toBeVisible()
  await page.reload()
  await expect(page.getByLabel('Unit type 1 Number of units')).toHaveValue('3')
  await expect(page.getByLabel('Unit type 1 Rent per unit per month (US dollars)')).toHaveValue('900')
  await expect(page.getByTestId('mf-door-count')).toHaveText('3')
  await page.getByRole('button', { name: 'Remove unit type 1' }).click()
  await expect(page.getByLabel('Unit type 1 Number of units')).toHaveCount(0)
})
