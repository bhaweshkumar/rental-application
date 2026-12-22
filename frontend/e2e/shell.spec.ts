import { expect, test } from '@playwright/test'

const DISABLED = ['Compare', 'Portfolio', 'Market Research', 'Reports', 'Settings']

test('navigates between live routes without a full page reload', async ({ page }) => {
  await page.goto('/')
  await page.evaluate(() => ((window as unknown as { __marker: string }).__marker = 'alive'))
  const nav = page.getByRole('navigation', { name: 'Primary' })

  await nav.getByRole('link', { name: 'Evaluate Property' }).click()
  await expect(page).toHaveURL(/\/evaluate\/new$/)
  await expect(page.getByRole('heading', { name: 'Evaluate Property' })).toBeVisible()
  await expect(nav.getByRole('link', { name: 'Evaluate Property' })).toHaveAttribute('aria-current', 'page')

  await nav.getByRole('link', { name: 'My Properties' }).click()
  await expect(page).toHaveURL(/\/properties$/)
  await expect(nav.getByRole('link', { name: 'My Properties' })).toHaveAttribute('aria-current', 'page')

  await nav.getByRole('link', { name: 'Home' }).click()
  await expect(page).toHaveURL(/\/$/)

  expect(await page.evaluate(() => (window as unknown as { __marker?: string }).__marker)).toBe('alive')
})

test('unavailable items are not links and say so', async ({ page }) => {
  await page.goto('/')
  const nav = page.getByRole('navigation', { name: 'Primary' })
  for (const label of DISABLED) {
    await expect(nav.getByRole('link', { name: label })).toHaveCount(0)
    const item = nav.locator('[aria-disabled="true"]', { hasText: label })
    await expect(item).toContainText('Not yet available')
  }
})

test('skip link moves focus to main content', async ({ page }) => {
  await page.goto('/')
  await page.keyboard.press('Tab')
  const skip = page.getByRole('link', { name: 'Skip to main content' })
  await expect(skip).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.locator('main#main')).toBeFocused()
})

test('keyboard Tab reaches the navigation items in order', async ({ page }) => {
  await page.goto('/')
  await page.keyboard.press('Tab') // skip link
  for (const name of ['Home', 'Evaluate Property', 'My Properties']) {
    await page.keyboard.press('Tab')
    await expect(page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name })).toBeFocused()
  }
})

test('invalid step redirects to property; unknown path shows 404', async ({ page }) => {
  await page.goto('/evaluations/abc/bogus')
  await expect(page).toHaveURL(/\/evaluations\/abc\/property$/)
  await page.goto('/nope')
  await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible()
})

test('narrow screens collapse navigation behind a menu button', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 })
  await page.goto('/')
  const nav = page.getByRole('navigation', { name: 'Primary' })
  await expect(nav).toBeHidden()
  await page.getByRole('button', { name: 'Menu' }).click()
  await expect(nav.getByRole('link', { name: 'My Properties' })).toBeVisible()
  await nav.getByRole('link', { name: 'My Properties' }).click()
  await expect(nav).toBeHidden()
})
