import { spawn, type ChildProcess } from 'node:child_process'
import { rmSync } from 'node:fs'
import { resolve } from 'node:path'

import { expect, test } from '@playwright/test'

// REQ-VUE-09: restarting the backend keeps data. Own backend (port 8100) and own SQLite file, behind
// its own Vite server (5174), so killing it cannot affect other specs or backend/rental_platform.db.
const PORT = 8100
const DB = '/tmp/rental-e2e-restart.db'
let server: ChildProcess | null = null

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
  // The app creates and migrates a fresh DB itself on startup; poll until it answers.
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

test('create, fill, reach Analysis, restart backend, resume: identical values', async ({ page }) => {
  rmSync(DB, { force: true })
  await startBackend()

  await page.goto('/app/deals/new')
  await page.getByLabel('Evaluation name').fill('Restart check')
  await page.getByLabel('Property address').fill('9 Elm Ct')
  await page.getByRole('button', { name: 'Start evaluation' }).click()
  await expect(page).toHaveURL(/\/property$/)

  await page.getByLabel('Asset type').selectOption('Single-Family')
  await page.getByLabel('State').selectOption('Texas')
  await page.getByLabel('Square feet').fill('1500')
  await page.getByLabel('Year built').fill('1995')
  await page.getByLabel('Purchase price').fill('200000')
  await page.getByRole('button', { name: 'Next: Income' }).click()
  await page.getByLabel('Monthly rent').fill('2400')
  await page.getByLabel('Other monthly income').fill('50')
  await page.getByLabel('Vacancy').fill('6')
  await page.getByRole('button', { name: 'Next: Expenses' }).click()
  await page.getByLabel('Property taxes').fill('3000')
  await page.getByLabel('Insurance').fill('1200')
  await page.getByLabel('HOA dues').fill('0')
  await page.getByLabel('Property management').fill('200')
  await page.getByLabel('Maintenance reserve').fill('100')
  await page.getByLabel('Owner-paid utilities').fill('0')
  await page.getByLabel('Other expenses').fill('25')
  await page.getByRole('button', { name: 'Next: Financing' }).click()
  await page.getByRole('radio', { name: 'Financed' }).check()
  await page.getByLabel('Down payment entry').selectOption('LTV %')
  await page.getByLabel('Loan-to-value (LTV)').fill('75')
  await page.getByLabel('Interest rate', { exact: true }).fill('7')
  await page.getByLabel('Loan term').fill('30')
  await page.getByLabel('Closing costs').fill('3')
  await page.getByRole('button', { name: 'Next: Value-add' }).click()
  await page.getByRole('button', { name: 'Next: Analysis' }).click()
  await expect(page).toHaveURL(/\/analysis$/)
  await expect(page.getByTestId('value-noi')).not.toHaveText('Not available yet')

  const readValues = () =>
    page.locator('[data-testid^="value-"]').evaluateAll((els) =>
      Object.fromEntries(els.map((e) => [e.getAttribute('data-testid'), e.textContent?.trim() ?? ''])),
    )
  const before = await readValues()
  expect(Object.keys(before).length).toBeGreaterThan(5)

  await stopBackend()
  await startBackend()
  await page.reload()
  // A complete evaluation is not offered as "Resume"; open it from Recent evaluations (saved step is analysis).
  await page.goto('/')
  await page.getByRole('link', { name: 'Restart check' }).click()
  await expect(page).toHaveURL(/\/analysis$/)
  await expect(page.getByTestId('value-noi')).toHaveText(before['value-noi']!)
  expect(await readValues()).toEqual(before)
})
