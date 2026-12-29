import AxeBuilder from '@axe-core/playwright'
import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// Phase 32 (docs/specs/phase-32-leasing-module-spec.md, REQ-3206): lease a vacant unit, change rent, end it; lease from a listing; axe.
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']

async function axe(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(TAGS).analyze()
  expect(results.violations.filter((v) => v.impact === 'serious' || v.impact === 'critical')).toEqual([])
}

async function seed(request: APIRequestContext, label: string) {
  const p = (await (await request.post('/api/v1/properties', { data: { name: `Lease ${label} ${Date.now()}`, address: '12 Lease Ln' } })).json()).data
  const u = (await (await request.post(`/api/v1/properties/${p.id}/units`, { data: { label: 'L1' } })).json()).data
  return `/app/listings/${p.id}/units/${u.id}`
}

async function fillLease(page: Page, rent: string) {
  await page.getByLabel('Tenant name').fill('Pat Tenant')
  await page.getByLabel('Start date').fill('2026-12-01')
  await page.getByLabel('End date', { exact: true }).fill('2027-11-30')
  await page.getByLabel('Monthly rent, USD').fill(rent)
  await page.getByLabel('Security deposit, USD').fill('1000')
}

test('lease a vacant unit, change rent, end the lease', async ({ page, request }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto(await seed(request, 'Direct'))
  await expect(page.getByTestId('unit-status')).toHaveText('Vacant')
  await page.getByTestId('new-lease').click()
  await fillLease(page, '1400')
  await page.getByTestId('lease-save').click()
  await expect(page.getByTestId('unit-status')).toHaveText('Leased')
  await expect(page.getByTestId('active-lease')).toContainText('Pat Tenant')
  await expect(page.getByTestId('active-lease')).toContainText('$1,400.00')

  await page.getByTestId('change-lease-rent').click()
  await page.getByLabel('Monthly rent, USD').fill('1500')
  await page.getByTestId('lease-save').click()
  await expect(page.getByTestId('active-lease')).toContainText('$1,500.00')
  await expect(page.getByTestId('lease-history')).toContainText('changed 1 time')

  await page.getByTestId('end-lease').click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await page.getByTestId('end-lease-confirm').click()
  await expect(page.getByTestId('unit-status')).toHaveText('Vacant')
  await expect(page.getByTestId('active-lease')).toHaveCount(0)
  await expect(page.getByTestId('lease-history')).toContainText('Completed')
})

test('create a lease from an active listing', async ({ page, request }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto(await seed(request, 'Listing'))
  await page.getByTestId('new-listing').click()
  await page.getByLabel('Asking rent per month, USD').fill('1500')
  await page.getByLabel('Available on').fill('2026-12-01')
  await page.getByTestId('listing-save').click()
  await expect(page.getByTestId('unit-status')).toHaveText('Listed')
  await page.getByTestId('lease-from-listing').click()
  await fillLease(page, '1500')
  await page.getByTestId('lease-save').click()
  await expect(page.getByTestId('unit-status')).toHaveText('Leased')
  await expect(page.getByTestId('active-lease')).toContainText('Pat Tenant')
  await expect(page.getByTestId('listing-history')).toContainText('Rented')
  await axe(page)
})
