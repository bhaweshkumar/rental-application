import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

// Phase 20 saved views (docs/specs/phase-20-saved-views-deals-spec.md, REQ-2101 to REQ-2104, NFR-2102).
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']
const tag = () => Math.random().toString(36).slice(2, 8)

async function seed(request: import('@playwright/test').APIRequestContext, t: string) {
  const ids: string[] = []
  for (const name of [`Zed ${t}`, `Amy ${t}`]) {
    const r = await request.post('/api/v1/evaluations', { data: { name, address: `1 Oak ${t}` } })
    expect(r.ok()).toBeTruthy()
    ids.push((await r.json()).data.id)
  }
  return ids
}

test('save, star, apply and board journey survives a reload', async ({ page, request }) => {
  const t = tag()
  const [zed] = await seed(request, t)
  await page.goto('/app/deals')
  await page.getByLabel('Search evaluations').fill(t)
  await page.getByTestId(`star-${zed}`).click()
  await page.getByTestId('starred-filter').click()
  await expect(page.getByTestId('section-analysis').getByRole('row').filter({ hasText: t })).toHaveCount(1)

  await page.getByTestId('views-toggle').click()
  await page.getByLabel('View name').fill(`Mine ${t}`)
  await page.getByTestId('view-save').click()
  await expect(page.getByTestId('view-status')).toHaveText(`View Mine ${t} saved.`)
  await page.getByTestId('layout-board').click()

  await page.reload()
  await expect(page.getByTestId('deals-board')).toBeVisible()
  await expect(page.getByTestId(`star-${zed}`)).toHaveAttribute('aria-pressed', 'true')
  await page.getByTestId('views-toggle').click()
  await page.getByTestId('view-apply-0').click()
  await expect(page.getByTestId('view-status')).toHaveText(`View Mine ${t} applied.`)
  await expect(page.getByTestId('active-view')).toHaveText(`View: Mine ${t}`)
  await page.getByTestId('layout-board').click()
  await expect(page.getByTestId('active-view')).toHaveText('View: Custom')

  await page.getByTestId('view-delete-0').click()
  await page.getByTestId('view-delete-confirm-0').click()
  await expect(page.getByText('No saved views yet.')).toBeVisible()
})

for (const width of [320, 1280]) {
  test(`axe on Deals with Views open and Board on at ${width}px`, async ({ page, request }) => {
    const t = tag()
    await seed(request, t)
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/app/deals')
    await page.getByTestId('views-toggle').click()
    await page.getByLabel('View name').fill(`A ${t}`)
    await page.getByTestId('view-save').click()
    // The top bar already overflows at 320px on this base (Phase 13 not merged), so check that Board adds no width.
    const docWidth = () => page.evaluate(() => document.documentElement.scrollWidth)
    const before = await docWidth()
    await page.getByTestId('layout-board').click()
    await expect(page.getByTestId('deals-board')).toBeVisible()
    expect(await docWidth()).toBeLessThanOrEqual(before)
    expect(await page.getByTestId('deals-board').evaluate((el) => el.getBoundingClientRect().right <= window.innerWidth + 1)).toBe(true)
    await page.emulateMedia({ reducedMotion: 'reduce' })
    const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze()
    expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
  })
}
