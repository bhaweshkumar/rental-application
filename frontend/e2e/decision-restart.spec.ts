import { spawn, type ChildProcess } from 'node:child_process'
import { rmSync } from 'node:fs'
import { resolve } from 'node:path'

import { expect, test, type APIRequestContext } from '@playwright/test'

// Slice 2 NFR: decision records survive a backend restart with the same Outdated labels.
// Own backend (port 8100) and own SQLite file, behind the restart Vite server (5174).
const PORT = 8100
const DB = '/tmp/rental-e2e-decision-restart.db'
let server: ChildProcess | null = null

const FILLED = {
  property: { state: 'Texas', asset_type: 'Single-Family', sq_ft: 1500, year_built: 1995, market_phase: 'Expansion' },
  purchase_price: 200000,
  financing: { purchase_mode: 'financed', mode: 'LTV %', ltv_pct: 75, interest_rate_pct: 7.0, term_years: 30, closing_costs_pct: 3 },
  income: { monthly_rent: 2400, monthly_other_income: 50, vacancy_pct: 6 },
  expenses: {
    annual_property_taxes: 3000, annual_insurance: 1200, monthly_hoa: 0, monthly_property_management: 200,
    monthly_maintenance_reserve: 100, monthly_owner_paid_utilities: 0, monthly_other_expenses: 25,
  },
  rent_ready_repairs: 1500,
}

async function startBackend() {
  server = spawn(
    '.venv/bin/python',
    ['-m', 'uvicorn', 'app.main:create_app', '--factory', '--host', '127.0.0.1', '--port', String(PORT)],
    {
      cwd: resolve(process.cwd(), '../backend'),
      env: { ...process.env, DEPLOYMENT_MODE: 'local', LOCAL_AUTH_DISABLED: 'true', DATABASE_URL: `sqlite:///${DB}` },
      stdio: 'ignore',
    },
  )
  await expect
    .poll(() => fetch(`http://127.0.0.1:${PORT}/api/v1/evaluations`).then((r) => r.ok, () => false), { timeout: 30000 })
    .toBe(true)
}

async function stopBackend() {
  const proc = server
  server = null
  if (!proc || proc.exitCode !== null) return
  const exited = new Promise((done) => proc.once('exit', done))
  proc.kill('SIGTERM')
  await exited
}

test.afterEach(stopBackend)

async function seedFilled(request: APIRequestContext) {
  const res = await request.post('/api/v1/evaluations', { data: { name: 'Decision restart', address: '9 Elm Ct' } })
  expect(res.ok()).toBeTruthy()
  const id = (await res.json()).data.id as string
  const put = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: FILLED } })
  expect(put.ok()).toBeTruthy()
  return id
}

test('save, decide, edit, restart backend: same records and Outdated labels', async ({ page, request }) => {
  rmSync(DB, { force: true })
  await startBackend()
  const id = await seedFilled(request)

  await page.goto(`/app/deals/${id}/analysis`)
  await page.getByTestId('save-analysis').click()
  await expect(page.getByTestId('save-analysis-status')).toContainText('Analysis saved.')

  await page.goto(`/app/deals/${id}/decision`)
  await page.getByTestId('decide-pursue').click()
  await expect(page.getByTestId('decision-message')).toContainText('Recorded: pursue.')

  const put = await request.put(`/api/v1/evaluations/${id}`, {
    data: { expected_revision: 2, inputs: { income: { monthly_rent: 2600 } } },
  })
  expect(put.ok()).toBeTruthy()

  await page.goto(`/app/deals/${id}/history`)
  const outdatedBefore = page.getByText('Outdated: inputs changed since this record was made')
  await expect(outdatedBefore).toHaveCount(2)
  const historyBefore = await page.locator('main').textContent()

  await stopBackend()
  await startBackend()

  await page.goto(`/app/deals/${id}/history`)
  await expect(outdatedBefore).toHaveCount(2)
  await expect(page.locator('main')).toHaveText(historyBefore!)
})
