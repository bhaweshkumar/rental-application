import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

// Phase 27 Market page (docs/specs/phase-27-market-data-adapters-spec.md, REQ-2806, NFR-2803).
// The provider and market APIs are mocked at the browser: no key file is written and no RentCast call is made.
const ok = (data: unknown) => ({ status: 200, contentType: 'application/json', body: JSON.stringify({ success: true, data, error: null }) })
const AT = '2026-12-24T00:00:00+00:00'
const fig = (o: object) => ({ key: 'rent_estimate', label: 'Rent estimate', value: 2000, unit: 'usd_per_month', period: 'monthly', range_low: 1800, range_high: 2200, as_of: AT, source: 'RentCast', kind: 'provider_estimate', ...o })

test('market page looks up an address, labels every figure, and passes axe', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.route('**/api/v1/providers/rentcast', (r) => r.fulfill(ok({ configured: true, key_hint: '0000', consent: true, consent_updated_at: AT })))
  await page.route('**/api/v1/market/lookup', (r) =>
    r.fulfill(ok({
      address_used: '1 Test Way', cached: false, stale_reason: null, as_of: AT, source: 'RentCast',
      figures: [fig({}), fig({ key: 'value_estimate', label: 'Value estimate', value: null, unit: 'usd', period: 'point_in_time', range_low: null, range_high: null })],
      sections: [{ name: 'rent', status: 'available', code: null }],
    })),
  )
  await page.goto('/app/market')
  await expect(page.getByRole('heading', { name: 'Market' })).toBeVisible()
  await page.getByLabel('Property address').fill('1 Test Way, Nowhere')
  await page.keyboard.press('Enter')
  await expect(page.getByTestId('fig-rent_estimate')).toContainText('$2,000')
  await expect(page.getByTestId('fig-rent_estimate')).toContainText('RentCast, retrieved')
  await expect(page.getByTestId('fig-value_estimate')).toContainText('Unavailable')
  await expect(page.getByRole('button', { name: 'Refresh' })).toBeVisible()
  const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze()
  expect(axe.violations).toEqual([])
})
