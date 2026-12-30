import { expect, test, type Page } from '@playwright/test'

// Phase 5e lead notifications (docs/specs/phase-5-lead-notifications-spec.md, REQ-541 to REQ-548).
// Written but NOT executed in the authoring session: the owner's servers occupy :8000 and :5173, and
// Playwright reuses them. Run after stopping them: NODE_USE_SYSTEM_CA=1 npm run test:e2e
const tag = () => Math.random().toString(36).slice(2, 8)


// Rotating an existing secret asks first (H5 D3); a first Generate does not.
async function generateSecret(page: Page) {
  await page.getByTestId('webhook-generate').click()
  if (await page.getByTestId('webhook-confirm').isVisible()) await page.getByTestId('webhook-confirm').click()
}

test('badge counts new leads, opening one clears it, Mark all seen clears the rest', async ({ page, request }) => {
  await page.goto('/app/settings/integrations')
  await generateSecret(page)
  const secret = (await page.getByTestId('webhook-secret').textContent()) ?? ''
  const post = (address: string) =>
    request.post('http://localhost:8000/api/v1/webhooks/leads', { data: { address, contact_name: 'Dummy Seller' }, headers: { 'X-Webhook-Secret': secret } })
  const [a, b] = [`${tag()} Notify Ave`, `${tag()} Notify Rd`]
  expect((await post(a)).status()).toBe(201)
  expect((await post(b)).status()).toBe(201)

  await page.goto('/app/deals')
  const nav = page.getByRole('link', { name: /^Deals, \d+ new leads?$/ })
  await expect(nav).toBeVisible()
  const before = Number(/(\d+) new/.exec((await nav.getAttribute('aria-label')) ?? '')?.[1])
  expect(before).toBeGreaterThanOrEqual(2)

  const rowA = page.getByRole('row').filter({ hasText: a })
  await expect(rowA.getByTestId('new-marker')).toBeVisible()
  await page.getByTestId('new-filter').click()
  await expect(page.getByTestId('new-filter')).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByRole('row').filter({ hasText: b })).toBeVisible()
  await page.getByTestId('new-filter').click()

  await rowA.getByRole('link', { name: /Resume/ }).click()
  await expect(page.getByTestId('lead-details')).toBeVisible()
  await page.goto('/app/deals')
  await expect(page.getByRole('row').filter({ hasText: a }).getByTestId('new-marker')).toHaveCount(0)

  await page.getByTestId('mark-all-seen').click()
  await expect(page.getByTestId('new-marker')).toHaveCount(0)
  await expect(page.getByRole('link', { name: /\d+ new leads?/ })).toHaveCount(0)
  await expect(page.getByTestId('mark-all-seen')).toBeFocused()
})
