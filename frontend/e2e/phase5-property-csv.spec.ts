import { expect, test } from '@playwright/test'

// Phase 5 property CSV import (docs/specs/phase-5-property-csv-import-spec.md, REQ-501 to REQ-507).
// Written but NOT executed in the authoring session: the owner's servers occupy :8000 and :5173, and
// Playwright reuses them. Run after stopping them: NODE_USE_SYSTEM_CA=1 npm run test:e2e
const tag = () => Math.random().toString(36).slice(2, 8)

test('CSV import creates an incomplete evaluation, skips a duplicate and lists ignored columns', async ({ page }) => {
  const street = `${tag()} Maple St`
  const csv = `Property Address,State,Price,Rent,Owner Name\n${street},TX,"$200,000",1500,x\n${street},TX,,,\n`
  await page.goto('/app/deals/import')
  await page.getByLabel('Property list (CSV)').check()
  await page.getByLabel('Property list CSV file').setInputFiles({ name: 'p.csv', mimeType: 'text/csv', buffer: Buffer.from(csv) })

  await page.getByTestId('import-commit').click() // Phase 21: preview first, then commit
  const report = page.locator('[data-testid="import-report"]')
  await expect(report).toContainText('Imported 1, skipped 1, failed 0.')
  await expect(report).toContainText('Ignored columns: Owner Name')
  await expect(page.getByText(street).first()).toBeVisible()
})
