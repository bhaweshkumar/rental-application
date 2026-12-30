import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

// Phase 34: collapsible sidebar, section toggles, Ctrl+B and axe (docs/specs/phase-34-nav-ui-spec.md).
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']
const toggle = (page: Page) => page.getByTestId('sidebar-toggle')
const primary = (page: Page) => page.getByRole('navigation', { name: 'Primary' })

// Scoped to the shell chrome (top bar and sidebar). Page content is covered by the route sweeps and depends on data other specs create.
async function scan(page: Page) {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const { violations } = await new AxeBuilder({ page }).include('header').include('#primary-nav').withTags(TAGS).analyze()
  expect(violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
  const wide = await page.evaluate(() =>
    [...document.querySelectorAll('header *, #primary-nav *')]
      .filter((el) => el.getBoundingClientRect().width > 0 && el.getBoundingClientRect().right > document.documentElement.clientWidth)
      .slice(0, 5)
      .map((el) => `${el.tagName}.${el.className}`),
  )
  expect(wide).toEqual([])
}

test.describe('sidebar rail and sub-menus', () => {
  test.use({ viewport: { width: 1280, height: 800 } })

  test.beforeEach(async ({ page }) => {
    await page.goto('/app/deals')
    await page.evaluate(() => localStorage.removeItem('rental.nav'))
    await page.reload()
  })

  test('collapse persists across reload and expands again', async ({ page }) => {
    await expect(toggle(page)).toHaveAttribute('aria-expanded', 'true')
    await toggle(page).click()
    await expect(toggle(page)).toHaveAttribute('aria-label', 'Expand sidebar')
    await expect(page.locator('.shell')).toHaveClass(/rail/)
    await page.reload()
    await expect(page.locator('.shell')).toHaveClass(/rail/)
    await expect(primary(page).getByRole('link', { name: 'Deals' })).toBeVisible()
    await toggle(page).click()
    await expect(page.locator('.shell')).not.toHaveClass(/rail/)
  })

  test('a closed Deals sub-menu stays closed after reload', async ({ page }) => {
    await expect(primary(page).getByRole('link', { name: 'Pipeline' })).toBeVisible()
    await page.getByRole('button', { name: 'Deals pages' }).click()
    await expect(primary(page).getByRole('link', { name: 'Pipeline' })).toHaveCount(0)
    await page.reload()
    await expect(primary(page).getByRole('link', { name: 'Pipeline' })).toHaveCount(0)
    await page.getByRole('button', { name: 'Deals pages' }).click()
    await expect(primary(page).getByRole('link', { name: 'Pipeline' })).toBeVisible()
  })

  test('Ctrl+B toggles the rail', async ({ page }) => {
    await page.keyboard.press('Control+b')
    await expect(page.locator('.shell')).toHaveClass(/rail/)
    await page.keyboard.press('Control+b')
    await expect(page.locator('.shell')).not.toHaveClass(/rail/)
  })

  test('arrow keys move through nav links', async ({ page }) => {
    await toggle(page).focus()
    await page.keyboard.press('ArrowDown')
    await expect(primary(page).getByRole('link', { name: 'Home' })).toBeFocused()
    await page.keyboard.press('End')
    await expect(primary(page).getByRole('link', { name: 'Settings' })).toBeFocused()
  })
})

test.describe('axe and overflow, expanded and collapsed', () => {
  for (const width of [320, 1280]) {
    for (const path of ['/app', '/app/deals']) {
      for (const collapsed of [false, true]) {
        test(`${path} at ${width}px ${collapsed ? 'collapsed' : 'expanded'}`, async ({ page }) => {
          await page.setViewportSize({ width, height: 800 })
          await page.goto(path)
          await page.evaluate((c) => localStorage.setItem('rental.nav', JSON.stringify({ collapsed: c, closed: [] })), collapsed)
          await page.reload()
          await expect(page.locator('main')).toBeVisible()
          await scan(page)
        })
      }
    }
  }
})
