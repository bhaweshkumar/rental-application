import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

// Phase 17 manual comps and ARV range (docs/specs/phase-17-manual-comps-arv-spec.md, REQ-1801 to REQ-1805).
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']
const COMPS = [
  { address: '10 Elm St', price: '400000', sqft: '1500', adj: ['8000', '-3000'] },
  { address: '12 Elm St', price: '410000', sqft: '1450', adj: [] as string[] },
  { address: '14 Elm St', price: '430000', sqft: '1600', adj: [] as string[] },
]

async function addComp(page: Page, c: (typeof COMPS)[number]) {
  await page.getByLabel('Address', { exact: true }).fill(c.address)
  await page.getByLabel('Sale price (USD)').fill(c.price)
  await page.getByLabel('Square feet').fill(c.sqft)
  await page.getByLabel('Sold date').fill('2026-01-15')
  for (const [n, amount] of c.adj.entries()) {
    await page.getByRole('button', { name: 'Add adjustment' }).click()
    await page.getByLabel(`Adjustment ${n + 1} label`).fill(`Adj ${n + 1}`)
    await page.getByLabel(`Adjustment ${n + 1} amount (USD)`).fill(amount)
  }
  await page.getByTestId('save-comp').click()
  await expect(page.getByTestId('comps-notice')).toHaveText('Comp added.')
}

async function scan(page: Page) {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze()
  expect(violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
}

async function newEvaluation(request: import('@playwright/test').APIRequestContext, name: string) {
  const res = await request.post('/api/v1/evaluations', { data: { name, address: '1 Oak St' } })
  return (await res.json()).data.id as string
}

test('add three comps, accept as ARV, see ARV and label on the Rehab and ARV step', async ({ page, request }) => {
  const id = await newEvaluation(request, 'Comps journey')
  await page.goto(`/app/deals/${id}/value_add`)
  await page.getByTestId('arv-comps-link').click()
  await expect(page.getByRole('heading', { level: 1, name: 'Comps and ARV' })).toBeVisible()
  await expect(page.getByTestId('comps-unknown')).toContainText('Add at least 3 comps')
  await expect(page.getByTestId('accept-arv')).toBeDisabled()

  for (const c of COMPS) await addComp(page, c)
  await expect(page.getByTestId('comps-arv')).toHaveText('$410,000.00')
  await expect(page.getByTestId('comps-range')).toContainText('$407,500.00 to $420,000.00')
  await expect(page.getByTestId('comps-confidence')).toContainText('confidence')

  await page.getByTestId('accept-arv').click()
  await expect(page.getByTestId('comps-accepted')).toContainText('Accepted ARV $410,000.00 from 3 comps')
  await page.getByRole('link', { name: 'Back to Rehab and ARV' }).click()
  await expect(page.getByLabel('After-repair value (ARV)')).toHaveValue('410000')
  await expect(page.getByTestId('arv-comps-label')).toContainText('From 3 manual comps')

  await page.getByLabel('After-repair value (ARV)').fill('415000')
  await page.getByLabel('After-repair value (ARV)').blur()
  await expect(page.getByTestId('arv-comps-label')).toHaveCount(0)
})

test('keyboard-only add and remove, and no horizontal scroll at 320px', async ({ page, request }) => {
  const id = await newEvaluation(request, 'Comps keyboard')
  await page.setViewportSize({ width: 320, height: 800 })
  await page.goto(`/app/deals/${id}/comps`)
  await page.getByLabel('Address', { exact: true }).focus()
  await page.keyboard.type('5 Pine Rd')
  await page.keyboard.press('Tab')
  await page.keyboard.type('300000')
  await page.keyboard.press('Tab')
  await page.keyboard.type('1200')
  await page.keyboard.press('Tab')
  await page.getByLabel('Sold date').fill('2026-01-10')
  await page.getByTestId('save-comp').focus()
  await page.keyboard.press('Enter')
  await expect(page.getByTestId('comps-notice')).toHaveText('Comp added.')
  // The app top bar overflows at 320px before Phase 13 (pre-existing), so check the comps content, not the document.
  expect(await page.evaluate(() => [...document.querySelectorAll('main *')].filter((e) => !e.closest('.table-wrap')).every((e) => e.getBoundingClientRect().right <= document.documentElement.clientWidth + 1))).toBe(true)
  await page.getByRole('button', { name: 'Remove comp 5 Pine Rd' }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByTestId('comps-notice')).toHaveText('Comp removed.')
})

for (const width of [320, 1280]) {
  test(`axe on the comps screen at ${width}px`, async ({ page, request }) => {
    const id = await newEvaluation(request, `Comps axe ${width}`)
    await page.setViewportSize({ width, height: 900 })
    await page.goto(`/app/deals/${id}/comps`)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await scan(page)
    for (const c of COMPS) await addComp(page, c)
    await page.getByRole('button', { name: 'Add adjustment' }).click()
    await page.getByTestId('save-comp').click() // shows field errors
    await expect(page.locator('.field-error').first()).toBeVisible()
    await scan(page)
  })
}
