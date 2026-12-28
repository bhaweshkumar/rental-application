import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

// Phase 21 CSV import dry run (docs/specs/phase-21-csv-import-dry-run-spec.md, REQ-2201 to REQ-2205).
const tag = () => Math.random().toString(36).slice(2, 8)
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']

async function choose(page: import('@playwright/test').Page, street: string) {
  const csv = `address,price,rent\n${street},200000,1500\n${tag()} Elm St,xx,yy\n`
  await page.goto('/app/deals/import')
  await page.getByLabel('Property list (CSV)').check()
  await page.getByLabel('Property list CSV file').setInputFiles({ name: 'p.csv', mimeType: 'text/csv', buffer: Buffer.from(csv) })
}

test('preview creates nothing, commit imports', async ({ page, request }) => {
  const street = `${tag()} Maple St`
  const before = (await (await request.get('/api/v1/evaluations')).json()).data.items.length
  await choose(page, street)
  const preview = page.getByTestId('import-preview')
  await expect(preview).toContainText('Preview, nothing imported yet')
  await expect(preview).toContainText('Would import 1, skip 0, fail 1.')
  await expect(preview).toContainText('invalid fields: monthly_rent, purchase_price')
  expect((await (await request.get('/api/v1/evaluations')).json()).data.items).toHaveLength(before)

  await page.getByTestId('import-commit').click()
  await expect(page.getByTestId('import-report')).toContainText('Imported 1, skipped 0, failed 1.')
  expect((await (await request.get('/api/v1/evaluations')).json()).data.items).toHaveLength(before + 1)
})

test('axe: preview state has no violations', async ({ page }) => {
  await choose(page, `${tag()} Oak St`)
  await expect(page.getByTestId('import-preview')).toBeVisible()
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze()
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
})
