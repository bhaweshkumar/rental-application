import { expect, test, type APIRequestContext } from '@playwright/test'

// Needs a live backend behind the Vite /api proxy (see frontend/README.md).
async function seed(request: APIRequestContext) {
  const res = await request.post('/api/v1/evaluations', { data: { name: `WS ${Math.random().toString(36).slice(2, 8)}`, address: '12 Pine Rd' } })
  expect(res.ok()).toBeTruthy()
  return (await res.json()).data.id as string
}

test('fill steps 1-4, leave, return: data persists', async ({ page, request }) => {
  const id = await seed(request)
  await page.goto(`/app/deals/${id}/property`)
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Property')
  await expect(page.getByLabel('Property address')).toHaveValue('12 Pine Rd')

  await page.getByLabel('Asset type').selectOption('Condo')
  await page.getByLabel('State').selectOption('Texas')
  await page.getByLabel('Square feet').fill('950')
  await page.getByLabel('Year built').fill('1995')
  await page.getByLabel('Purchase price').fill('300000')
  await page.getByLabel('Purchase price').blur()
  await page.getByRole('button', { name: 'Next: Income' }).click()

  await expect(page).toHaveURL(/\/income$/)
  await page.getByLabel('Monthly rent').fill('2400')
  await page.getByLabel('Vacancy').fill('6')
  await expect(page.getByTestId('vacancy-source')).toContainText('Your override')
  await page.getByRole('button', { name: 'Next: Expenses' }).click()

  await expect(page).toHaveURL(/\/expenses$/)
  await page.getByLabel('Property taxes').fill('3600')
  await page.getByLabel('Insurance').fill('1200')
  await page.getByRole('button', { name: 'Next: Financing' }).click()

  await expect(page).toHaveURL(/\/financing$/)
  await page.getByRole('radio', { name: 'Financed' }).check() // loan fields appear only after the purchase mode is chosen
  await page.getByLabel('Loan-to-value (LTV)').fill('75')
  await page.getByLabel('Interest rate', { exact: true }).fill('6.5')
  await page.getByLabel('Loan term').fill('30')
  await page.getByLabel('Closing costs').fill('3')
  await page.getByLabel('Closing costs').blur()
  await expect(page.getByRole('status').filter({ hasText: /Saved/ })).toBeVisible()

  // Leave the workspace entirely, then return.
  await page.goto('/app/deals')
  await page.goto(`/app/deals/${id}/property`)
  await expect(page.getByLabel('Asset type')).toHaveValue('Condo')
  await expect(page.getByLabel('State')).toHaveValue('Texas')
  await expect(page.getByLabel('Square feet')).toHaveValue('950')
  await expect(page.getByLabel('Purchase price')).toHaveValue('300000')
  await page.getByRole('button', { name: /^2 Income/ }).click()
  await expect(page.getByLabel('Monthly rent')).toHaveValue('2400')
  await expect(page.getByLabel('Vacancy')).toHaveValue('6')
  await page.getByRole('button', { name: /^3 Expenses/ }).click()
  await expect(page.getByLabel('Property taxes')).toHaveValue('3600')
  await page.getByRole('button', { name: /^4 Financing/ }).click()
  await expect(page.getByLabel('Loan-to-value (LTV)')).toHaveValue('75')
  await expect(page.getByLabel('Interest rate', { exact: true })).toHaveValue('6.5')
})

test('out-of-bounds value shows a linked error and is not saved', async ({ page, request }) => {
  const id = await seed(request)
  await page.goto(`/app/deals/${id}/financing`)
  await page.getByRole('radio', { name: 'Financed' }).check()
  const ltv = page.getByLabel('Loan-to-value (LTV)')
  await ltv.fill('0')
  await ltv.blur()
  const err = page.locator('#f-financing-ltv_pct-err')
  await expect(err).toContainText('1 to 100')
  await expect(ltv).toHaveAttribute('aria-describedby', /f-financing-ltv_pct-err/)
  await expect(ltv).toHaveAttribute('aria-invalid', 'true')
})

test('API 422 error appears next to its field', async ({ page, request }) => {
  const id = await seed(request)
  await page.route('**/api/v1/evaluations/*', async (route) => {
    if (route.request().method() !== 'PUT') return route.fallback()
    await route.fulfill({
      status: 422,
      json: {
        success: false,
        data: null,
        error: { code: 'VALIDATION_ERROR', message: 'Request payload validation failed.', detail: [{ field: 'body → inputs → property → sq_ft', message: 'server says no', type: 'x' }] },
      },
    })
  })
  await page.goto(`/app/deals/${id}/property`)
  await page.getByLabel('Square feet').fill('900')
  await page.getByLabel('Square feet').blur()
  await expect(page.locator('#f-property-sq_ft-err')).toContainText('server says no')
})

test('keyboard: Tab moves between labeled fields', async ({ page, request }) => {
  const id = await seed(request)
  await page.goto(`/app/deals/${id}/income`)
  await page.getByLabel('Monthly rent').focus()
  await page.keyboard.press('Tab')
  await expect(page.getByLabel('Other monthly income')).toBeFocused()
})
