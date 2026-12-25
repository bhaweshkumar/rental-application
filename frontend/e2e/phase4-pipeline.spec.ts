import { expect, test } from '@playwright/test'

// Phase 4 pipeline journey (docs/specs/2026-12-20-phase-4-portfolio-lead-management-spec.md, Amendment A1).
// Written but NOT executed in the authoring session: the owner's servers occupy :8000 and :5173, and
// Playwright reuses them. Run after stopping them: NODE_USE_SYSTEM_CA=1 npm run test:e2e
const tag = () => Math.random().toString(36).slice(2, 8)

test('status change moves the row, persists after reload, and shows in Activity', async ({ page, request }) => {
  const name = `P4 ${tag()}`
  const res = await request.post('/api/v1/evaluations', { data: { name, address: '1 Oak St' } })
  expect(res.ok()).toBeTruthy()
  const id = (await res.json()).data.id as string

  await page.goto('/properties')
  const analysis = page.locator('[data-testid="section-analysis"]')
  await expect(analysis.getByText(name)).toBeVisible()

  await page.getByLabel(`Status of ${name}`).selectOption('under_contract')
  await expect(page.getByRole('status').filter({ hasText: `${name} moved from Analysis to Under Contract.` })).toBeVisible()
  await expect(page.locator('[data-testid="section-under_contract"]').getByText(name)).toBeVisible()
  await expect(page.getByRole('heading', { name: /^Under Contract \(\d+\)$/ })).toBeVisible()

  await page.reload()
  await expect(page.locator('[data-testid="section-under_contract"]').getByText(name)).toBeVisible()

  const detail = await (await request.get(`/api/v1/evaluations/${id}`)).json()
  expect(detail.data.revision).toBe(1)
  expect(detail.data.status).toBe('under_contract')

  await page.goto(`/evaluations/${id}/activity`)
  await expect(page.getByText('Status changed: Analysis to Under Contract')).toBeVisible()
})
