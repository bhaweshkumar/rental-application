import { expect, test } from '@playwright/test'

// Phase 5a provider settings (docs/specs/phase-5-provider-settings-spec.md, REQ-519).
// Written but NOT executed in the authoring session: the owner's servers occupy :8000 and :5173, and
// Playwright reuses them. The provider API is mocked at the browser, so no key file is written and no
// RentCast call is made. Run after stopping the servers: NODE_USE_SYSTEM_CA=1 npm run test:e2e
const ok = (data: unknown) => ({ status: 200, contentType: 'application/json', body: JSON.stringify({ success: true, data, error: null }) })

test('settings page saves a key, enables consent and previews a lookup', async ({ page }) => {
  let state = { configured: false, key_hint: null as string | null, consent: false, consent_updated_at: null as string | null }
  await page.route('**/api/v1/providers/rentcast**', async (route) => {
    const req = route.request()
    const path = new URL(req.url()).pathname
    if (path.endsWith('/key') && req.method() === 'PUT') state = { ...state, configured: true, key_hint: '0000' }
    if (path.endsWith('/consent')) state = { ...state, consent: req.postDataJSON().allowed }
    if (path.endsWith('/lookup')) {
      return route.fulfill(ok({
        property: { status: 'available', data: { formatted_address: '1 Test Way', property_type: 'Single Family', bedrooms: 3, bathrooms: null, square_feet: null, year_built: null, lot_size: null, latest_annual_property_tax: null, tax_year: null, source: 'RentCast', retrieved_at: '2026-12-24T00:00:00+00:00' } },
        rent: { status: 'unavailable', code: 'not_found', message: 'x' },
        value: { status: 'unavailable', code: 'rate_limited', message: 'x' },
      }))
    }
    return route.fulfill(ok(path.endsWith('/test') ? { ok: true, code: null } : state))
  })

  await page.goto('/')
  await page.getByRole('link', { name: 'Settings' }).click()
  await expect(page.getByRole('heading', { name: 'Settings' })).toBeVisible()
  await page.getByLabel('API key', { exact: true }).fill('test-key-0000')
  await page.getByRole('button', { name: 'Save key' }).click()
  await expect(page.getByText('ending 0000')).toBeVisible()
  await page.getByLabel('Allow sending property addresses to RentCast').check()
  await page.getByRole('button', { name: 'Test connection' }).click()
  await expect(page.getByTestId('test-result')).toBeVisible()
  await page.getByTestId('lookup-address').fill('1 Test Way')
  await page.getByRole('button', { name: 'Look up' }).click()
  await expect(page.getByTestId('prop-bathrooms')).toHaveText('Unavailable')
  await expect(page.getByTestId('rent-section')).toContainText('no result')
})
