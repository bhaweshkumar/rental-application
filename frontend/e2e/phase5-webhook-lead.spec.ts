import { expect, test } from '@playwright/test'

// Phase 5d webhook lead intake (docs/specs/phase-5-webhook-lead-intake-spec.md, REQ-531 to REQ-539).
// Written but NOT executed in the authoring session: the owner's servers occupy :8000 and :5173, and
// Playwright reuses them. Run after stopping them: NODE_USE_SYSTEM_CA=1 npm run test:e2e
const tag = () => Math.random().toString(36).slice(2, 8)

test('generate a secret, post a lead, see the Lead tag and details, rotate, delete', async ({ page, request }) => {
  const street = `${tag()} Lead Ave`
  await page.goto('/app/settings/integrations')
  await page.getByTestId('webhook-generate').click()
  const secret = (await page.getByTestId('webhook-secret').textContent()) ?? ''
  expect(secret.length).toBeGreaterThan(20)

  const hook = (s: string, body: object, extra: Record<string, string> = {}) =>
    request.post('http://localhost:8000/api/v1/webhooks/leads', { data: body, headers: { 'X-Webhook-Secret': s, ...extra } })
  const first = await hook(secret, { address: street, contact_name: 'Dummy Seller', notes: 'call after 5' }, { 'X-Delivery-Id': tag() })
  expect(first.status()).toBe(201)
  expect((await hook(secret, { address: street.toUpperCase() })).status()).toBe(200)

  await page.goto('/app/deals')
  const row = page.getByRole('listitem').filter({ hasText: street })
  await expect(row.getByTestId('lead-tag')).toBeVisible()
  await row.getByRole('link', { name: /Resume/ }).click()
  await expect(page.getByTestId('lead-details')).toContainText('Dummy Seller')

  await page.goto('/app/settings/integrations')
  await page.getByTestId('webhook-generate').click()
  await expect(page.getByTestId('webhook-secret')).not.toHaveText(secret)
  expect((await hook(secret, { address: `${tag()} Old St` })).status()).toBe(401)
  await page.getByTestId('webhook-delete').click()
  await expect(page.getByTestId('webhook-state')).toContainText('off')
})
