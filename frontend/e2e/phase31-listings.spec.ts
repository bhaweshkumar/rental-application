import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

// Phase 31 (docs/specs/phase-31-listings-module-spec.md): convert a closed deal, list a unit, end the listing as rented; axe.
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']

async function axe(page: import('@playwright/test').Page) {
  const results = await new AxeBuilder({ page }).withTags(TAGS).analyze()
  expect(results.violations.filter((v) => v.impact === 'serious' || v.impact === 'critical')).toEqual([])
}

test('convert a closed deal, create and end a listing, check history', async ({ page, request }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const name = `Listing Deal ${Date.now()}`
  const created = await request.post('/api/v1/evaluations', { data: { name, address: '5 Listing Ln' } })
  const id = (await created.json()).data.id as string
  const closed = await request.patch(`/api/v1/evaluations/${id}/status`, { data: { status: 'closed', operation_id: crypto.randomUUID() } })
  expect(closed.ok()).toBe(true)

  await page.goto('/app/deals')
  await page.getByRole('button', { name: `Convert ${name} to a property` }).click()
  await expect(page.getByRole('heading', { level: 1, name })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Unit 1' })).toBeVisible()
  await axe(page)

  await page.getByRole('link', { name: 'Unit 1' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Unit 1' })).toBeVisible()
  await expect(page.getByTestId('unit-status')).toHaveText('Vacant')
  await page.getByTestId('new-listing').click()
  await page.getByLabel('Asking rent per month, USD').fill('1500')
  await page.getByLabel('Available on').fill('2026-12-01')
  await page.getByLabel('Posted on (optional, separate sites with commas)').fill('Zillow, Craigslist')
  await page.getByTestId('listing-save').click()
  await expect(page.getByTestId('unit-status')).toHaveText('Listed')
  await expect(page.getByTestId('active-listing')).toContainText('$1,500.00')
  await axe(page)

  await page.getByTestId('end-listing').click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await page.getByLabel('Why is it ending?').selectOption('rented')
  await expect(page.getByTestId('end-note')).toBeVisible()
  await page.getByTestId('end-confirm').click()
  await expect(page.getByTestId('unit-status')).toHaveText('Leased')
  await expect(page.getByTestId('listing-history')).toContainText('Rented')

  // A second conversion opens the same property instead of creating another.
  await page.goto('/app/deals')
  await page.getByRole('button', { name: `Convert ${name} to a property` }).click()
  await expect(page.getByRole('heading', { level: 1, name })).toBeVisible()
  const list = await (await request.get('/api/v1/properties')).json()
  expect(list.data.items.filter((p: { deal_id: string | null }) => p.deal_id === id)).toHaveLength(1)
})

test('archiving a property with an active listing is blocked with a clear message', async ({ page, request }) => {
  const p = (await (await request.post('/api/v1/properties', { data: { name: `Blocked ${Date.now()}`, address: '9 Block Rd' } })).json()).data
  const u = (await (await request.post(`/api/v1/properties/${p.id}/units`, { data: { label: 'A1' } })).json()).data
  expect((await request.post(`/api/v1/units/${u.id}/listings`, { data: { asking_rent: 900, available_on: '2026-12-01', channels: [] } })).ok()).toBe(true)
  await page.goto(`/app/listings/${p.id}`)
  await page.getByTestId('property-archive').click()
  await expect(page.getByTestId('archive-blocked')).toContainText('End the listing first')
})
