import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

// Phase 15 Quick mode (docs/specs/phase-15-quick-mode-verdict-spec.md, REQ-1601 to REQ-1611, NFR-1603).
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']

async function fillQuick(page: Page) {
  await page.goto('/app/deals/quick')
  await expect(page.getByRole('heading', { level: 1, name: 'Quick verdict' })).toBeVisible()
  await page.getByLabel('Purchase price (USD)').fill('200000')
  await page.getByLabel('Monthly rent (USD)').fill('2400')
  await page.getByLabel('Monthly expenses (total) (USD)').fill('900')
  await page.getByLabel('Down payment (USD)').fill('50000')
}

test('Quick journey: New analysis link, verdict, edit an assumption, Go deeper', async ({ page }) => {
  await page.goto('/app/deals/new')
  await page.getByRole('link', { name: 'Quick verdict (about 1 minute)' }).click()
  await expect(page).toHaveURL(/\/app\/deals\/quick$/)
  await fillQuick(page)

  await expect(page.getByTestId('quick-verdict-status')).toBeVisible()
  await expect(page.getByTestId('quick-estimate-tag')).toHaveText('Quick estimate, based on assumptions')
  await expect(page.getByTestId('quick-assumption-count')).toContainText('5 suggested')
  await expect(page.getByTestId('quick-tag-interest_rate_pct')).toHaveText('Suggested')

  await page.getByLabel(/Interest rate/).fill('6.25')
  await expect(page.getByTestId('quick-tag-interest_rate_pct')).toHaveText('Edited')
  await expect(page.getByTestId('quick-assumption-count')).toContainText('4 suggested')

  await page.getByTestId('quick-deeper').click()
  await expect(page).toHaveURL(/\/app\/deals\/[^/]+\/property$/)
})

test('Quick screen passes axe at 1280px and 320px', async ({ page }) => {
  await fillQuick(page)
  await expect(page.getByTestId('quick-verdict-status')).toBeVisible()
  await page.emulateMedia({ reducedMotion: 'reduce' })
  for (const width of [1280, 320]) {
    await page.setViewportSize({ width, height: 900 })
    const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze()
    expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
  }
  // The app-shell top bar overflows at 320px until Phase 13 lands, so only the Quick content is checked.
  const wide = await page.evaluate(() =>
    [...document.querySelectorAll('.page-section *')].filter((e) => e.getBoundingClientRect().right > document.documentElement.clientWidth + 1).map((e) => e.tagName),
  )
  expect(wide).toEqual([])
})
