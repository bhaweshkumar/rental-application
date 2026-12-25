import { expect, test } from '@playwright/test'

// Phase 5b enrichment (docs/specs/phase-5-enrichment-arv-spec.md, REQ-521 to REQ-529).
// Written but NOT executed in the authoring session: the owner's servers occupy :8000 and :5173, and
// Playwright reuses them. The provider API is mocked at the browser, so no key file is written and no
// RentCast call is made. Run after stopping the servers: NODE_USE_SYSTEM_CA=1 npm run test:e2e
const ok = (data: unknown) => ({ status: 200, contentType: 'application/json', body: JSON.stringify({ success: true, data, error: null }) })
const AT = '2026-12-24T00:00:00+00:00'

test('look up, apply rent with provenance, then an edit removes the label', async ({ page, request }) => {
  const created = await request.post('/api/v1/evaluations', { data: { name: `P5b ${Date.now()}`, address: '1 Test Way, Austin, TX' } })
  const id = (await created.json()).data.id as string

  await page.route('**/api/v1/providers/rentcast**', async (route) => {
    const path = new URL(route.request().url()).pathname
    if (path.endsWith('/lookup')) {
      return route.fulfill(ok({
        property: { status: 'available', data: { formatted_address: '1 Test Way', property_type: 'Single Family', bedrooms: 3, bathrooms: 2, square_feet: 1800, year_built: 1990, lot_size: null, latest_annual_property_tax: null, tax_year: null, asset_type_suggestion: 'Single-Family', source: 'RentCast', retrieved_at: AT } },
        rent: { status: 'available', data: { estimate: 2500, range_low: 2300, range_high: 2700, comparable_count: 4, source: 'RentCast', retrieved_at: AT } },
        value: { status: 'unavailable', code: 'rate_limited', message: 'The provider rate limit was reached. Try again later.' },
      }))
    }
    return route.fulfill(ok({ configured: true, key_hint: '0000', consent: true, consent_updated_at: AT }))
  })

  await page.goto(`/evaluations/${id}/property`)
  await page.getByRole('button', { name: 'Look up property data' }).click()
  await page.getByTestId('apply-monthly_rent').click()
  await expect(page.getByText(/Saved at/)).toBeVisible()

  await page.goto(`/evaluations/${id}/income`)
  await expect(page.getByTestId('source-monthly_rent')).toContainText('RentCast, 2026-12-24')
  await page.getByLabel('Monthly rent').fill('2600')
  await expect(page.getByTestId('source-monthly_rent')).toHaveCount(0)
})
