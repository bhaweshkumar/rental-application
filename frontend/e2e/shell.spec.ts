import { expect, test } from '@playwright/test'

const PLANNED = ['Portfolio', 'Leasing', 'Stays', 'Rent & Ledger', 'Maintenance', 'Sales']

test('old bookmarks redirect to the workspace routes and keep the query', async ({ page }) => {
  await page.goto('/')
  await expect(page).toHaveURL(/\/app$/)
  await page.goto('/compare?ids=a&ids=b&metric=cash_on_cash')
  await expect(page).toHaveURL(/\/app\/deals\/compare\?ids=a&ids=b&metric=cash_on_cash$/)
  await page.goto('/evaluations/abc/income')
  await expect(page).toHaveURL(/\/app\/deals\/abc\/income$/)
  await page.goto('/settings')
  await expect(page).toHaveURL(/\/app\/settings\/integrations$/)
  await page.goBack()
  await expect(page).not.toHaveURL(/\/settings$/) // replace: Back does not loop
})

test('navigates between live routes without a full page reload', async ({ page }) => {
  await page.goto('/app')
  await page.evaluate(() => ((window as unknown as { __marker: string }).__marker = 'alive'))
  const nav = page.getByRole('navigation', { name: 'Primary' })

  await nav.getByRole('link', { name: 'Deals' }).click()
  await expect(page).toHaveURL(/\/app\/deals$/)
  await expect(nav.getByRole('link', { name: 'Deals' })).toHaveAttribute('aria-current', 'page')

  await nav.getByRole('link', { name: 'New analysis' }).click()
  await expect(page).toHaveURL(/\/app\/deals\/new$/)
  await expect(page.getByRole('heading', { name: 'New analysis' })).toBeVisible()
  await expect(nav.getByRole('link', { name: 'Deals' })).toHaveAttribute('aria-current', 'page')

  await nav.getByRole('link', { name: 'Home' }).click()
  await expect(page).toHaveURL(/\/app$/)

  expect(await page.evaluate(() => (window as unknown as { __marker?: string }).__marker)).toBe('alive')
})

test('planned modules are links to a Coming soon page', async ({ page }) => {
  await page.goto('/app')
  const nav = page.getByRole('navigation', { name: 'Primary' })
  for (const label of PLANNED) {
    await nav.getByRole('link', { name: label }).click()
    await expect(page.getByRole('heading', { name: label })).toBeVisible()
    await expect(page.getByTestId('module-placeholder')).toContainText('Coming soon')
    await expect(nav.getByRole('link', { name: label })).toHaveAttribute('aria-current', 'page')
  }
})

test('skip link moves focus to main content', async ({ page }) => {
  await page.goto('/app')
  await page.keyboard.press('Tab')
  const skip = page.getByRole('link', { name: 'Skip to main content' })
  await expect(skip).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.locator('main#main')).toBeFocused()
})

test('keyboard Tab reaches the navigation items in order', async ({ page }) => {
  await page.goto('/app')
  await page.keyboard.press('Tab') // skip link
  for (let i = 0; i < 4; i++) await page.keyboard.press('Tab') // top bar: search, + New, notifications, account
  await page.keyboard.press('Tab') // sidebar collapse toggle (Phase 34)
  for (const name of ['Home', 'Deals']) {
    await page.keyboard.press('Tab')
    await expect(page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name })).toBeFocused()
  }
})

test('invalid step redirects to property; unknown path shows 404', async ({ page }) => {
  await page.goto('/app/deals/abc/bogus')
  await expect(page).toHaveURL(/\/app\/deals\/abc\/property$/)
  await page.goto('/nope')
  await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible()
})

test('narrow screens collapse navigation behind a menu button', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 })
  await page.goto('/app')
  const nav = page.getByRole('navigation', { name: 'Primary' })
  await expect(nav).toBeHidden()
  await page.getByRole('button', { name: 'Menu' }).click()
  await expect(nav.getByRole('link', { name: 'Deals' })).toBeVisible()
  await nav.getByRole('link', { name: 'Deals' }).click()
  await expect(nav).toBeHidden()
})
