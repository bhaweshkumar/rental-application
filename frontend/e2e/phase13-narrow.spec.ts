import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

// Phase 13 (docs/specs/phase-13-narrow-screen-target-size-spec.md, REQ-1402 to REQ-1405).
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']
const noPageScroll = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)
async function scan(page: Page) {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze()
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
}

test('top bar fits at 320px with a 99+ badge, keeps names, and the brand shows only when wide', async ({ page, request }) => {
  await request.post('/api/v1/evaluations', { data: { name: 'Narrow', address: '1 Oak St' } })
  await page.setViewportSize({ width: 320, height: 800 })
  await page.goto('/app/deals')
  await page.evaluate(() => {
    const bell = document.querySelector('[data-testid="topbar-bell"]')!
    const badge = document.createElement('span')
    badge.className = 'bell-badge'
    badge.textContent = '99+'
    for (const a of bell.attributes) if (a.name.startsWith('data-v-')) badge.setAttribute(a.name, a.value)
    bell.append(badge)
  })
  expect(await noPageScroll(page)).toBe(true)
  await expect(page.locator('.brand')).toBeHidden()
  await expect(page.getByRole('button', { name: 'Search or jump…' })).toBeVisible()
  await expect(page.getByRole('link', { name: /^Notifications/ })).toBeVisible()
  await page.setViewportSize({ width: 1280, height: 800 })
  await expect(page.locator('.brand')).toBeVisible()
})

test('strategy picker has no target-size violation', async ({ page }) => {
  await page.goto('/app/deals/new')
  await expect(page.getByRole('radiogroup')).toBeVisible()
  await scan(page)
})

for (const width of [320, 1280]) {
  test(`deals at ${width}px: no page scroll, no axe violation`, async ({ page, request }) => {
    await request.post('/api/v1/evaluations', { data: { name: 'Narrow deals', address: '2 Oak St' } })
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/app/deals')
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.getByRole('link', { name: /^Resume / }).first()).toBeVisible()
    await scan(page)
    expect(await noPageScroll(page)).toBe(true)
  })
}
