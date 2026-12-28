import { randomUUID } from 'node:crypto'

import AxeBuilder from '@axe-core/playwright'
import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

// Phase 1 exit gate (docs/specs/product-north-star-spec.md section 8): cash, financed, incomplete, and
// edited-after-decision journeys, plus archive. Money values are hardcoded from the backend fixture
// (backend/tests/test_evaluations_api.py) so Vue is never the oracle. Counts that depend on the shared
// e2e database are compared as before/after deltas read from the API.
const WCAG_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']
const FINANCED = { purchase_mode: 'financed', mode: 'LTV %', ltv_pct: 75, interest_rate_pct: 7.0, term_years: 30, closing_costs_pct: 3 }
const BASE = {
  property: { state: 'Texas', asset_type: 'Single-Family', sq_ft: 1500, year_built: 1995, market_phase: 'Expansion' },
  purchase_price: 200000,
  income: { monthly_rent: 2400, monthly_other_income: 50, vacancy_pct: 6 },
  expenses: {
    annual_property_taxes: 3000, annual_insurance: 1200, monthly_hoa: 0, monthly_property_management: 200,
    monthly_maintenance_reserve: 100, monthly_owner_paid_utilities: 0, monthly_other_expenses: 25,
  },
  rent_ready_repairs: 1500,
}
const FILLED = { ...BASE, financing: FINANCED }
// Cash: no loan inputs at all; closing costs and repairs still gate initial cash.
const CASH = { ...BASE, financing: { purchase_mode: 'cash', closing_costs_pct: 3 } }
// Financed but the rate, term, and closing costs were never sent: the suggestions are unconfirmed.
const GAPS = { ...BASE, financing: { purchase_mode: 'financed', mode: 'LTV %', ltv_pct: 75 } }

interface Seeded { id: string; name: string; revision: number }
async function seed(request: APIRequestContext, inputs: object): Promise<Seeded> {
  const name = `P1 ${Math.random().toString(36).slice(2, 8)}`
  const res = await request.post('/api/v1/evaluations', { data: { name, address: '1 Oak St' } })
  expect(res.ok()).toBeTruthy()
  const id = (await res.json()).data.id as string
  const put = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs } })
  expect(put.ok()).toBeTruthy()
  return { id, name, revision: (await put.json()).data.revision as number }
}
const decide = (request: APIRequestContext, id: string, revision: number, type: string) =>
  request.post(`/api/v1/evaluations/${id}/decisions`, {
    data: { decision_type: type, expected_revision: revision, operation_id: randomUUID(), acknowledged_warnings: [] },
  })

interface Month { pursue: number; pass: number; investigate_further: number; complete_decisions: number; decisions_with_gaps: number }
const month = () => new Date().toISOString().slice(0, 7) // the panel buckets by UTC month
async function metrics(request: APIRequestContext): Promise<Month> {
  const res = await request.get('/api/v1/deals/metrics/local')
  expect(res.ok()).toBeTruthy()
  const all = (await res.json()).data as Record<string, Month>
  return all[month()] ?? { pursue: 0, pass: 0, investigate_further: 0, complete_decisions: 0, decisions_with_gaps: 0 }
}
// Row cells: recorded, pursue, pass, investigate, complete, gaps.
async function expectPanel(page: Page, m: Month) {
  await page.goto('/')
  const cells = page.getByTestId(`metrics-${month()}`).locator('td')
  await expect(cells.nth(1)).toHaveText(String(m.pursue))
  await expect(cells.nth(3)).toHaveText(String(m.investigate_further))
  await expect(cells.nth(4)).toHaveText(String(m.complete_decisions))
  await expect(cells.nth(5)).toHaveText(String(m.decisions_with_gaps))
}
async function scan(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze()
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
}
const value = (page: Page, k: string) => page.getByTestId(`value-${k}`)

test('financed: results, saved analysis, pursue, and the snapshot in history', async ({ page, request }) => {
  const { id } = await seed(request, FILLED)
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(value(page, 'noi')).toHaveText('$19,536.00')
  await expect(value(page, 'dscr')).toHaveText('1.63x')
  await expect(value(page, 'total_cash_required')).toHaveText('$57,500.00')
  await expect(page.getByTestId('verdict-status')).toContainText('Meets criteria')
  await expect(page.getByTestId('status-monthly_cash_flow')).toContainText('meets the $300 target')
  await expect(page.getByTestId('status-dscr')).toContainText('meets the 1.20 target')

  await page.getByTestId('save-analysis').click()
  await expect(page.getByTestId('save-analysis-status')).toContainText('Analysis saved.')
  await page.goto(`/app/deals/${id}/decision`)
  await page.getByTestId('decide-pursue').click()
  await expect(page.getByTestId('decision-message')).toContainText('Recorded: pursue.')

  await page.goto(`/app/deals/${id}/history`)
  await expect(page.getByRole('link', { name: 'Decision: Pursue' })).toBeVisible()
  await page.getByRole('link', { name: 'Saved analysis' }).click()
  await expect(page.getByText('Net operating income: $19,536.00')).toBeVisible()
  await expect(page.getByText('This record is read-only')).toBeVisible()
})

test('financed: rate, term, and closing costs never sent keep the evaluation incomplete until entered', async ({ page, request }) => {
  const { id } = await seed(request, GAPS)
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('incomplete')).toBeVisible()
  await expect(value(page, 'dscr')).toHaveText('Not available yet')

  await page.goto(`/app/deals/${id}/financing`)
  await page.getByLabel('Interest rate', { exact: true }).fill('7')
  await page.getByLabel('Loan term').fill('25')
  await page.getByLabel('Closing costs').fill('2')
  await page.getByLabel('Closing costs').blur()
  await expect(page.locator('.save-status').filter({ hasText: /^\s*Saved(\s+at\b.*)?\s*$/ })).toBeVisible()
  await page.getByRole('button', { name: /^6 Analysis/ }).click()
  await expect(page.getByTestId('incomplete')).toHaveCount(0)
  // $150,000 loan at 7% for 25 years; closing 2% = $4,000 (hardcoded oracle).
  await expect(value(page, 'monthly_payment')).toHaveText('$1,060.17')
  await expect(value(page, 'dscr')).toHaveText('1.54x')
  await expect(value(page, 'total_cash_required')).toHaveText('$55,500.00')
})

test('cash: DSCR not applicable, initial cash includes closing costs and repairs, pursue allowed', async ({ page, request }) => {
  const { id } = await seed(request, CASH)
  await page.goto(`/app/deals/${id}/analysis`)
  await expect(page.getByTestId('status-dscr')).toContainText('Not applicable')
  await expect(page.getByTestId('status-dscr')).toContainText('DSCR does not apply to cash purchases.')
  await expect(page.getByTestId('status-dscr')).not.toContainText('Not met')
  await expect(value(page, 'dscr')).toHaveText('No debt')
  await expect(page.getByTestId('incomplete')).toHaveCount(0)
  // 200,000 price + 6,000 closing (3%) + 1,500 repairs; cash flow is NOI / 12 with no debt service.
  await expect(value(page, 'closing_costs')).toHaveText('$6,000.00')
  await expect(value(page, 'total_cash_required')).toHaveText('$207,500.00')
  await expect(value(page, 'monthly_cash_flow')).toHaveText('$1,628.00')
  await scan(page)

  await page.goto(`/app/deals/${id}/decision`)
  await expect(page.getByTestId('decide-pursue')).not.toHaveAttribute('aria-disabled', 'true')
  await page.getByTestId('decide-pursue').click()
  await expect(page.getByTestId('decision-message')).toContainText('Recorded: pursue.')
})

test('cash: the financing step hides loan fields and keeps closing costs', async ({ page, request }) => {
  const res = await request.post('/api/v1/evaluations', { data: { name: `P1 ${Math.random().toString(36).slice(2, 8)}`, address: '1 Oak St' } })
  const id = (await res.json()).data.id as string
  const loanFields = ['Down payment entry', 'Loan-to-value (LTV)', 'Interest rate', 'Loan term']
  await page.goto(`/app/deals/${id}/financing`)
  await expect(page.getByRole('radio', { name: 'Cash' })).not.toBeChecked()
  await expect(page.getByRole('radio', { name: 'Financed' })).not.toBeChecked()
  await expect(page.getByLabel('Closing costs')).toHaveCount(0) // nothing to enter until a mode is chosen

  await page.getByRole('radio', { name: 'Cash' }).check()
  for (const label of loanFields) await expect(page.getByLabel(label, { exact: true })).toHaveCount(0)
  await expect(page.getByLabel('Closing costs')).toBeVisible()
  await scan(page)

  await page.getByRole('radio', { name: 'Financed' }).check()
  for (const label of loanFields) await expect(page.getByLabel(label, { exact: true })).toBeVisible()
  await page.getByRole('radio', { name: 'Cash' }).check()
  for (const label of loanFields) await expect(page.getByLabel(label, { exact: true })).toHaveCount(0)
  await expect(page.locator('.save-status').filter({ hasText: /^\s*Saved(\s+at\b.*)?\s*$/ })).toBeVisible()
})

test('incomplete: pursue blocked with a gaps list and link; investigate allowed and counted separately', async ({ page, request }) => {
  const gaps = await seed(request, GAPS)
  const full = await seed(request, FILLED)
  const before = await metrics(request)

  const blocked = await decide(request, gaps.id, gaps.revision, 'pursue')
  expect(blocked.status()).toBe(422)

  await page.goto(`/app/deals/${gaps.id}/decision`)
  await expect(page.getByTestId('decide-pursue')).toHaveAttribute('aria-disabled', 'true')
  await expect(page.locator('#why-pursue')).toContainText('Fill in the missing fields first')
  await expect(page.getByTestId('decide-investigate_further')).not.toHaveAttribute('aria-disabled', 'true')
  const link = page.locator('section[aria-labelledby="missing-h"] a')
  await expect(link).toHaveAttribute('href', `/app/deals/${gaps.id}/financing`)
  await link.click()
  await expect(page).toHaveURL(/\/financing$/)
  await expect(page.getByLabel('Interest rate', { exact: true })).toBeVisible()

  await page.goto(`/app/deals/${gaps.id}/decision`)
  await page.getByTestId('decide-investigate_further').click()
  await expect(page.getByTestId('decision-message')).toContainText('Recorded: investigate_further.')
  await page.goto(`/app/deals/${gaps.id}/history`)
  await page.getByRole('link', { name: 'Decision: Investigate further' }).click()
  await expect(page.getByRole('heading', { name: 'Missing at this time' })).toBeVisible()
  await expect(page.locator('section[aria-labelledby="miss-h"] p')).not.toHaveText('')

  // A complete pursue next to it: the panel keeps the two apart.
  expect((await decide(request, full.id, full.revision, 'pursue')).ok()).toBeTruthy()
  const after = await metrics(request)
  expect(after.decisions_with_gaps).toBe(before.decisions_with_gaps + 1)
  expect(after.complete_decisions).toBe(before.complete_decisions + 1)
  expect(after.investigate_further).toBe(before.investigate_further + 1)
  await expectPanel(page, after)
  await scan(page)
})

test('edited after a decision: history marks it Outdated, the snapshot stays read-only and unchanged, a new decision works', async ({ page, request }) => {
  const { id, revision } = await seed(request, FILLED)
  await page.goto(`/app/deals/${id}/decision`)
  await page.getByTestId('decide-pursue').click()
  await expect(page.getByTestId('decision-message')).toContainText('Recorded: pursue.')

  await page.goto(`/app/deals/${id}/history`)
  await expect(page.getByText('Outdated: inputs changed since this record was made')).toHaveCount(0)
  const first = page.getByRole('link', { name: 'Decision: Pursue' })
  const snapshotPath = (await first.getAttribute('href'))!
  await first.click()
  await expect(page.getByText('Net operating income: $19,536.00')).toBeVisible()

  // Input edit with the current revision.
  const edit = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: revision, inputs: { income: { monthly_rent: 2600 } } } })
  expect(edit.ok()).toBeTruthy()
  const afterInput = (await edit.json()).data.revision as number
  expect(afterInput).toBe(revision + 1)

  await page.goto(`/app/deals/${id}/history`)
  await expect(page.getByText('Outdated: inputs changed since this record was made')).toHaveCount(1)
  await page.goto(snapshotPath)
  await expect(page.getByText('Net operating income: $19,536.00')).toBeVisible() // still the values at decision time
  await expect(page.getByText('Outdated: inputs changed since this record was made')).toBeVisible()
  await expect(page.getByText('This record is read-only')).toBeVisible()
  await expect(page.locator('input, textarea')).toHaveCount(0)

  // A new decision on the edited evaluation is possible and is current.
  await page.goto(`/app/deals/${id}/decision`)
  await expect(page.getByText('Outdated: inputs changed since this decision.')).toBeVisible()
  await page.getByTestId('decide-pursue').click()
  await expect(page.getByTestId('decision-message')).toContainText('Recorded: pursue.')
  await page.goto(`/app/deals/${id}/history`)
  await expect(page.getByText('Outdated: inputs changed since this record was made')).toHaveCount(1)

  // A criterion target edit is an edit too: both decisions are now Outdated.
  const target = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: afterInput, inputs: { criteria: { dscr_target: 1.5 } } } })
  expect(target.ok()).toBeTruthy()
  expect((await target.json()).data.revision).toBe(afterInput + 1)
  await page.goto(`/app/deals/${id}/history`)
  await expect(page.getByText('Outdated: inputs changed since this record was made')).toHaveCount(2)
  await page.goto(snapshotPath)
  await expect(page.getByText('Net operating income: $19,536.00')).toBeVisible()
})

test('archive: leaves the active list, read-only when opened, unarchive restores editing, decisions still counted', async ({ page, request }) => {
  const { id, name, revision } = await seed(request, FILLED)
  const before = await metrics(request)
  expect((await decide(request, id, revision, 'pursue')).ok()).toBeTruthy()
  const counted = { ...before, pursue: before.pursue + 1, complete_decisions: before.complete_decisions + 1 }

  await page.goto('/app/deals')
  await expect(page.getByRole('link', { name: `Resume ${name}`, exact: true })).toBeVisible()
  await page.getByTestId(`archive-${id}`).click()
  await expect(page.getByTestId('archive-announcement')).toContainText(`${name} archived.`)
  await expect(page.getByRole('link', { name: `Resume ${name}`, exact: true })).toHaveCount(0)

  await page.getByTestId('archived-toggle').click()
  await expect(page.getByRole('heading', { name: 'Archived evaluations (read-only)' })).toBeVisible()
  await expect(page.getByTestId(`unarchive-${id}`)).toBeVisible()
  await expect(page.getByRole('link', { name: `View history of ${name}`, exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: `Resume ${name}`, exact: true })).toHaveCount(0)
  await scan(page)

  // Opening the URL directly: banner, disabled inputs, and the API refuses edits.
  await page.goto(`/app/deals/${id}/financing`)
  await expect(page.getByTestId('archived-banner')).toContainText('archived and read-only')
  await expect(page.getByRole('radio', { name: 'Cash' })).toBeDisabled()
  await expect(page.getByLabel('Closing costs')).toBeDisabled()
  await scan(page)
  await page.goto(`/app/deals/${id}/decision`)
  await expect(page.getByTestId('decide-pursue')).toBeDisabled()
  const refused = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: revision, inputs: { purchase_price: 250000 } } })
  expect(refused.status()).toBe(409)

  await expectPanel(page, counted) // archived decisions still count

  await page.goto('/app/deals')
  await page.getByTestId('archived-toggle').click()
  await page.getByTestId(`unarchive-${id}`).click()
  await expect(page.getByTestId('archive-announcement')).toContainText(`${name} restored to your active evaluations.`)
  await page.goto(`/app/deals/${id}/financing`)
  await expect(page.getByTestId('archived-banner')).toHaveCount(0)
  await expect(page.getByRole('radio', { name: 'Cash' })).toBeEnabled()
  await expect(page.getByLabel('Closing costs')).toBeEnabled()
  await page.goto('/app/deals')
  await expect(page.getByRole('link', { name: `Resume ${name}`, exact: true })).toBeVisible()
})
