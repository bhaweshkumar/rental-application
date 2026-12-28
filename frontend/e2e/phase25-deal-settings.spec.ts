import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

// Phase 25: owner default criteria (REQ-2604, REQ-2606, NFR-2603). One owner, one shared database: tests run in order.
test.describe.configure({ mode: 'serial' })
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']

test('set a default, open a new deal, see the owner default on Analysis', async ({ page, request }) => {
  await page.goto('/app/deals')
  await page.getByRole('link', { name: 'Deal settings' }).click()
  await expect(page).toHaveURL(/\/app\/deals\/settings$/)
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Deal settings')
  await expect(page.getByText('Built-in: $300.00')).toBeVisible()

  await page.getByLabel('Monthly cash flow target (US dollars per month)').fill('500')
  await page.getByLabel('DSCR target (ratio)').fill('1.35')
  await page.getByTestId('save-defaults').click()
  await expect(page.getByTestId('save-status')).toHaveText('Default targets saved.')
  await page.reload()
  await expect(page.getByLabel('DSCR target (ratio)')).toHaveValue('1.35')

  const res = await request.post('/api/v1/evaluations', { data: { name: 'P25 deal', address: '1 Oak St' } })
  const id = (await res.json()).data.id as string
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('source-monthly_cash_flow')).toHaveText('Your default: $500.00')
  await expect(page.getByTestId('source-dscr')).toHaveText('Your default: 1.35x')
})

test('an empty field resets to the built-in, and a zero is kept', async ({ page, request }) => {
  await page.goto('/app/deals/settings')
  await page.getByTestId('reset-monthly_cash_flow_target').click()
  await page.getByLabel('DSCR target (ratio)').fill('0')
  await page.getByTestId('save-defaults').click()
  await expect(page.getByTestId('save-status')).toHaveText('Default targets saved.')
  const d = (await (await request.get('/api/v1/deal-settings/criteria')).json()).data
  expect(d.monthly_cash_flow_target).toBeNull()
  expect(d.dscr_target).toBe(0)
  const res = await request.post('/api/v1/evaluations', { data: { name: 'P25 second', address: '2 Oak St' } })
  const id = (await res.json()).data.id as string
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('source-monthly_cash_flow')).toHaveText('Built-in: $300.00')
  await expect(page.getByTestId('source-dscr')).toHaveText('Your default: 0.00x')
})

test('settings page has no axe violations', async ({ page }) => {
  await page.goto('/app/deals/settings')
  await expect(page.getByTestId('save-defaults')).toBeVisible()
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze()
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
})
