import { expect, test, type Page, type TestInfo } from '@playwright/test'

// NFR-VUE-01 budgets: load < 2 s, UI interaction < 200 ms, calculation round trip < 500 ms.
// Runs against the dev server (chromium project) and the production build (preview project).
// Numbers are printed as one `TIMINGS {...}` line per measurement; they are copied into
// docs/specs/2026-12-21-vue-redesign-slice-1-spec.md (Appendix B).
const BUDGET = { loadMs: 2000, interactionMs: 200, calcMs: 500 }
const REPS = 5

const median = (xs: number[]) => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)]!
const round = (n: number) => Math.round(n * 10) / 10
const report = (info: TestInfo, name: string, values: number[], budget: number) => {
  const row = { project: info.project.name, metric: name, median_ms: round(median(values)), max_ms: round(Math.max(...values)), samples: values.map(round), budget_ms: budget }
  console.log(`TIMINGS ${JSON.stringify(row)}`)
  info.annotations.push({ type: name, description: `median ${row.median_ms} ms, max ${row.max_ms} ms (budget ${budget})` })
  return row
}
const usd = (n: number) => `$${n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`

async function seed(page: Page) {
  const res = await page.request.post('/api/v1/evaluations', { data: { name: 'Timing', address: '3 Fir St' } })
  const id = (await res.json()).data.id as string
  const put = await page.request.put(`/api/v1/evaluations/${id}`, {
    data: {
      expected_revision: 1,
      inputs: {
        property: { state: 'Texas', asset_type: 'Single-Family', sq_ft: 1500, year_built: 1995, market_phase: 'Expansion' },
        purchase_price: 200000,
        financing: { mode: 'LTV %', ltv_pct: 75, interest_rate_pct: 7.0, term_years: 30, closing_costs_pct: 3 },
        income: { monthly_rent: 2400, monthly_other_income: 50, vacancy_pct: 6 },
        expenses: { annual_property_taxes: 3000, annual_insurance: 1200, monthly_hoa: 0, monthly_property_management: 200, monthly_maintenance_reserve: 100, monthly_owner_paid_utilities: 0, monthly_other_expenses: 25 },
      },
    },
  })
  expect(put.ok()).toBeTruthy()
  return id
}

test('page load: Home interactive', async ({ page }, info) => {
  await page.goto('/') // first request of this run: the dev server may still be transforming modules
  await expect(page.getByTestId('count-total')).toBeVisible()
  report(info, 'load_first_request_of_run', [await page.evaluate(() => performance.now())], BUDGET.loadMs)
  const cold: number[] = []
  const warm: number[] = []
  for (let i = 0; i < REPS; i++) {
    const ctx = await page.context().browser()!.newContext({ baseURL: info.project.use.baseURL }) // empty HTTP cache
    const p = await ctx.newPage()
    await p.goto('/')
    await expect(p.getByTestId('count-total')).toBeVisible() // data loaded, links usable
    cold.push(await p.evaluate(() => performance.now())) // ms since navigation start
    await p.reload()
    await expect(p.getByTestId('count-total')).toBeVisible()
    warm.push(await p.evaluate(() => performance.now()))
    await ctx.close()
  }
  const row = report(info, 'load_empty_cache', cold, BUDGET.loadMs)
  report(info, 'load_reload_cached', warm, BUDGET.loadMs)
  expect(row.median_ms).toBeLessThan(BUDGET.loadMs)
})

test('interaction: keystroke to status, blur to Saved', async ({ page }, info) => {
  const id = await seed(page)
  await page.goto(`/app/deals/${id}/income`)
  const rent = page.getByLabel('Monthly rent')
  await expect(rent).toHaveValue('2400')
  await page.evaluate(() => {
    const w = window as unknown as { __m: Record<string, number> }
    w.__m = {}
    const status = document.querySelector('[role="status"]')!
    new MutationObserver(() => {
      const t = status.textContent ?? ''
      const now = performance.now()
      if (t.includes('Unsaved') && w.__m.dirty === undefined) w.__m.dirty = now
      if (t.includes('Saved at') && w.__m.saved === undefined && w.__m.blur !== undefined) w.__m.saved = now
    }).observe(status, { subtree: true, childList: true, characterData: true })
    document.addEventListener('keydown', () => (w.__m.key ??= performance.now()), { capture: true })
    document.addEventListener('focusout', () => (w.__m.blur ??= performance.now()), { capture: true })
  })
  const keyToStatus: number[] = []
  const blurToSaved: number[] = []
  for (let i = 0; i < REPS; i++) {
    await rent.focus()
    await page.evaluate(() => ((window as unknown as { __m: object }).__m = {}))
    await page.keyboard.press('ControlOrMeta+a')
    await page.keyboard.type(String(2500 + i))
    await expect(page.locator('.save-status')).toContainText('Unsaved')
    await page.keyboard.press('Tab')
    await expect(page.locator('.save-status')).toContainText('Saved at')
    const m = await page.evaluate(() => (window as unknown as { __m: Record<string, number> }).__m)
    // First keystroke of the burst is Ctrl+A; the typed digit that flips status is the first one after it.
    keyToStatus.push(m.dirty! - m.key!)
    blurToSaved.push(m.saved! - m.blur!)
  }
  // keyToStatus includes the typing delay between Ctrl+A and the first digit (Playwright round trip), so it is an upper bound.
  report(info, 'interaction_keystroke_to_unsaved_status', keyToStatus, BUDGET.interactionMs)
  const row = report(info, 'interaction_blur_to_saved', blurToSaved, BUDGET.interactionMs)
  expect(row.median_ms).toBeLessThan(BUDGET.interactionMs)
})

test('calc round trip: PUT to results shown', async ({ page }, info) => {
  const id = await seed(page)
  const put: number[] = []
  page.on('requestfinished', async (req) => {
    if (req.method() === 'PUT') {
      const t = req.timing()
      put.push(t.responseEnd - t.requestStart)
    }
  })
  const clickToResults: number[] = []
  for (let i = 0; i < REPS; i++) {
    const rent = 3000 + 100 * i
    await page.goto(`/app/deals/${id}/income`)
    const field = page.getByLabel('Monthly rent')
    await expect(field).toBeVisible()
    await field.fill(String(rent))
    const expected = usd((rent + 50) * 12 * 0.94) // oracle: EGI = (rent + other) * 12 * (1 - vacancy 6%)
    await page.evaluate((want) => {
      const w = window as unknown as { __t0?: number; __done?: Promise<number> }
      // Blur-save starts on pointerdown; that is the "PUT" start.
      document.addEventListener('pointerdown', () => (w.__t0 = performance.now()), { capture: true, once: true })
      w.__done = new Promise((resolve) => {
        const obs = new MutationObserver(() => {
          const el = document.querySelector('[data-testid="value-effective_gross_income"]')
          if (el?.textContent?.trim() === want) {
            obs.disconnect()
            resolve(performance.now())
          }
        })
        obs.observe(document.body, { subtree: true, childList: true, characterData: true })
      })
    }, expected)
    await page.getByRole('button', { name: /^6 Analysis/ }).click()
    const total = await page.evaluate(async () => {
      const w = window as unknown as { __t0: number; __done: Promise<number> }
      return (await w.__done) - w.__t0
    })
    clickToResults.push(total)
  }
  report(info, 'calc_put_server_roundtrip', put, BUDGET.calcMs)
  const row = report(info, 'calc_pointerdown_to_results_shown', clickToResults, BUDGET.calcMs)
  expect(row.median_ms).toBeLessThan(BUDGET.calcMs)
  expect(median(put)).toBeLessThan(BUDGET.calcMs)
})
