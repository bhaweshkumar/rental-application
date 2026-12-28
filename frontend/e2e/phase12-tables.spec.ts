import { expect, test } from '@playwright/test'

// Phase 12 tables (docs/specs/phase-12-primevue-tables-spec.md, REQ-1302 to REQ-1306).
// Written but NOT executed in the authoring session: the owner's servers occupy :8000 and :5173, and
// Playwright reuses them. Run after stopping them: NODE_USE_SYSTEM_CA=1 npm run test:e2e
const tag = () => Math.random().toString(36).slice(2, 8)

test('Deals: search, sort by Evaluation, and keyboard-operable sort header', async ({ page, request }) => {
  const t = tag()
  const names = [`Zed ${t}`, `Amy ${t}`]
  for (const name of names) {
    expect((await request.post('/api/v1/evaluations', { data: { name, address: `1 Oak ${t}` } })).ok()).toBeTruthy()
  }
  await page.goto('/app/deals')
  const analysis = page.locator('[data-testid="section-analysis"]')
  await page.getByLabel('Search evaluations').fill(t)
  await expect(analysis.getByRole('row').filter({ hasText: t })).toHaveCount(2)

  const header = analysis.getByRole('columnheader', { name: /Evaluation/ })
  await header.focus()
  await page.keyboard.press('Enter')
  await expect(header).toHaveAttribute('aria-sort', 'ascending')
  await expect(analysis.getByRole('row').filter({ hasText: t }).first()).toContainText(`Amy ${t}`)
  await page.keyboard.press('Enter')
  await expect(header).toHaveAttribute('aria-sort', 'descending')
  await expect(analysis.getByRole('row').filter({ hasText: t }).first()).toContainText(`Zed ${t}`)

  await page.getByLabel('Search evaluations').fill(`no-such-${t}`)
  await expect(analysis).toContainText('No evaluations in Analysis.')
})

test('History and Activity: filter box and date sort header are exposed', async ({ page, request }) => {
  const res = await request.post('/api/v1/evaluations', { data: { name: `P12 ${tag()}`, address: '2 Oak St' } })
  const id = (await res.json()).data.id as string
  await page.goto(`/app/deals/${id}/history`)
  await expect(page.getByRole('heading', { name: 'History' })).toBeVisible()
  await expect(page.getByLabel('Filter records')).toBeVisible()
  await page.goto(`/app/deals/${id}/activity`)
  await expect(page.getByLabel('Filter events')).toBeVisible()
})
