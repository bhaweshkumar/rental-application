import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

// NFR-VUE-03: axe (WCAG 2.0/2.1/2.2 A and AA) on every route. No rules are disabled.
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']
const STEPS = ['property', 'income', 'expenses', 'financing', 'value_add']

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

const FLIP_FILLED = {
  property: { state: 'Texas', sq_ft: 1500 },
  purchase_price: 200000,
  financing: { purchase_mode: 'financed', closing_costs_pct: 3 },
  value_add: { rehab_rate_per_sqft: 30, contingency_pct: 10, arv: 330000 },
  flip: { hold_months: 6, monthly_holding_costs: 1500, selling_costs_pct: 8, loan_mode: 'LTV %', loan_ltv_pct: 80, loan_rate_pct: 12, points_pct: 2 },
}

const WHOLESALE_FILLED = {
  purchase_price: 150000,
  value_add: { arv: 300000 },
  wholesale: { repair_estimate: 40000, assignment_fee: 12000, marketing_cost: 500, closing_costs: 1000 },
}

const STR_FILLED = {
  purchase_price: 300000,
  property: { state: 'Texas' },
  financing: { purchase_mode: 'cash', closing_costs_pct: 3 },
  str: {
    adr: 200, occupancy_pct: 65, avg_stay_nights: 3, cleaning_cost_per_turn: 80, platform_fee_pct: 3, management_pct: 20, str_tax_pct: 8,
    monthly_supplies: 150, monthly_utilities: 300, monthly_insurance: 200, monthly_property_taxes: 350, monthly_hoa: 0, monthly_software: 40,
    monthly_other_fixed: 0, furnishing_cost: 25000,
  },
}

const MULTIFAMILY_FILLED = {
  purchase_price: 500000,
  property: { state: 'Texas' },
  financing: { purchase_mode: 'cash', closing_costs_pct: 2 },
  multifamily: {
    units: [{ label: '1BR', count: 2, monthly_rent: 1100 }, { label: '2BR', count: 2, monthly_rent: 1400 }],
    vacancy_pct: 5, other_monthly_income: 200, expense_method: 'ratio', expense_ratio_pct: 40,
  },
}

async function scan(page: Page) {
  // base.css gates color transitions on no-preference; axe samples mid-transition otherwise (flaky color-contrast).
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze()
  const summary = violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)
  expect(summary).toEqual([])
}

test.describe('axe', () => {
  let id = ''

  test.beforeAll(async ({ request }) => {
    const res = await request.post('/api/v1/evaluations', { data: { name: 'A11y check', address: '1 Oak St' } })
    id = (await res.json()).data.id
    const put = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: FILLED } })
    expect(put.ok()).toBeTruthy()
  })

  for (const [name, path] of [['home', '/app'], ['new analysis', '/app/deals/new'], ['deals', '/app/deals'], ['compare', '/app/deals/compare'], ['import', '/app/deals/import'], ['settings', '/app/settings/integrations'], ['404', '/no-such-page']]) {
    test(`route ${name}`, async ({ page }) => {
      await page.goto(path!)
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await scan(page)
    })
  }

  test('new analysis with validation errors', async ({ page }) => {
    await page.goto('/app/deals/new')
    await page.getByRole('button', { name: 'Start evaluation' }).click()
    await expect(page.getByRole('alert').first()).toBeVisible()
    await scan(page)
  })

  test('new analysis strategy picker', async ({ page }) => {
    await page.goto('/app/deals/new')
    const group = page.getByRole('radiogroup')
    await expect(group.getByRole('radio')).toHaveCount(5) // LTR, Flip, Wholesale, STR, Multifamily (Phase 18)
    await expect(group.getByRole('radio', { name: 'Flip' })).not.toHaveAttribute('aria-disabled', 'true') // enabled in Phase 8
    await expect(group.getByRole('radio', { name: 'Wholesale' })).not.toHaveAttribute('aria-disabled', 'true') // enabled in Phase 9
    await expect(group.getByRole('radio', { name: 'Short-term rental' })).not.toHaveAttribute('aria-disabled', 'true') // enabled in Phase 11
    await scan(page)
  })

  for (const step of STEPS) {
    test(`evaluation step ${step}`, async ({ page }) => {
      await page.goto(`/app/deals/${id}/${step}`)
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await expect(page.locator('main input, main select').first()).toBeVisible()
      await scan(page)
    })
  }

  test('Flip steps, analysis and the Change strategy dialog (REQ-908, REQ-909, REQ-911, NFR-903)', async ({ page, request }) => {
    const res = await request.post('/api/v1/evaluations', { data: { name: 'A11y flip', address: '3 Oak St', strategy: 'flip' } })
    const flipId = (await res.json()).data.id as string
    const put = await request.put(`/api/v1/evaluations/${flipId}`, { data: { expected_revision: 1, inputs: FLIP_FILLED } })
    expect(put.ok()).toBeTruthy()
    for (const step of ['financing', 'value_add', 'flip']) {
      await page.goto(`/app/deals/${flipId}/${step}`)
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await expect(page.locator('main input, main select').first()).toBeVisible()
      await scan(page)
    }
    await page.goto(`/app/deals/${flipId}/analysis`)
    await expect(page.getByTestId('flip-analysis')).toBeVisible()
    await scan(page)
    await page.getByTestId('change-strategy').click()
    await expect(page.getByRole('dialog', { name: 'Change strategy' })).toBeVisible()
    await scan(page)
    await page.keyboard.press('Escape')
    await expect(page.getByRole('dialog', { name: 'Change strategy' })).toHaveCount(0)
  })

  test('Wholesale plan and analysis steps (REQ-1008, REQ-1009, NFR-1003)', async ({ page, request }) => {
    const res = await request.post('/api/v1/evaluations', { data: { name: 'A11y wholesale', address: '4 Oak St', strategy: 'wholesale' } })
    const wholesaleId = (await res.json()).data.id as string
    const put = await request.put(`/api/v1/evaluations/${wholesaleId}`, { data: { expected_revision: 1, inputs: WHOLESALE_FILLED } })
    expect(put.ok()).toBeTruthy()
    await page.goto(`/app/deals/${wholesaleId}/wholesale`)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.locator('main input, main select').first()).toBeVisible()
    await scan(page)
    await page.goto(`/app/deals/${wholesaleId}/analysis`)
    await expect(page.getByTestId('wholesale-analysis')).toBeVisible()
    await scan(page)
  })

  test('STR plan (with the 12-month table open) and analysis steps (REQ-1208, REQ-1209, NFR-1203)', async ({ page, request }) => {
    const res = await request.post('/api/v1/evaluations', { data: { name: 'A11y STR', address: '5 Pine St', strategy: 'str' } })
    const strId = (await res.json()).data.id as string
    const put = await request.put(`/api/v1/evaluations/${strId}`, { data: { expected_revision: 1, inputs: STR_FILLED } })
    expect(put.ok()).toBeTruthy()
    await page.goto(`/app/deals/${strId}/str`)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.locator('main input, main select').first()).toBeVisible()
    await page.getByTestId('str-months-toggle').click()
    await expect(page.getByRole('table')).toBeVisible()
    await scan(page)
    await page.goto(`/app/deals/${strId}/analysis`)
    await expect(page.getByTestId('str-analysis')).toBeVisible()
    await scan(page)
  })

  test('Multifamily unit mix and analysis steps (NFR-1903)', async ({ page, request }) => {
    const res = await request.post('/api/v1/evaluations', { data: { name: 'A11y multifamily', address: '6 Birch St', strategy: 'multifamily' } })
    const mfId = (await res.json()).data.id as string
    const put = await request.put(`/api/v1/evaluations/${mfId}`, { data: { expected_revision: 1, inputs: MULTIFAMILY_FILLED } })
    expect(put.ok()).toBeTruthy()
    await page.goto(`/app/deals/${mfId}/multifamily`)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.getByRole('table')).toBeVisible()
    await scan(page)
    await page.goto(`/app/deals/${mfId}/analysis`)
    await expect(page.getByTestId('multifamily-analysis')).toBeVisible()
    await scan(page)
  })

  test('evaluation step analysis', async ({ page }) => {
    await page.goto(`/app/deals/${id}/analysis`)
    await expect(page.getByTestId('value-noi')).toHaveText('$19,536.00')
    await expect(page.getByTestId('projection')).toBeVisible()
    await expect(page.getByTestId('refinance')).toBeVisible()
    await expect(page.getByTestId('depreciation')).toBeVisible()
    await scan(page)
  })

  test('financing step with a field error', async ({ page }) => {
    await page.goto(`/app/deals/${id}/financing`)
    const ltv = page.getByLabel('Loan-to-value (LTV)')
    await ltv.fill('0')
    await ltv.blur()
    await expect(page.locator('#f-financing-ltv_pct-err')).toBeVisible()
    await scan(page)
  })

  test('failed-save state, then analysis with missing inputs', async ({ page, request }) => {
    const res = await request.post('/api/v1/evaluations', { data: { name: 'A11y empty', address: '2 Oak St' } })
    const empty = (await res.json()).data.id as string
    await page.goto(`/app/deals/${empty}/income`)
    await page.route('**/api/v1/evaluations/*', (route) => (route.request().method() === 'PUT' ? route.abort() : route.fallback()))
    await page.getByLabel('Monthly rent').fill('1000')
    await page.getByRole('button', { name: /^6 Analysis/ }).click()
    await expect(page.getByRole('button', { name: 'Retry' })).toBeVisible()
    await scan(page) // failed-save state (the user stays on the step)
    await page.unroute('**/api/v1/evaluations/*')
    await page.getByRole('button', { name: 'Retry' }).click()
    await expect(page.locator('.save-status')).toContainText('Saved')
    await page.getByRole('button', { name: /^6 Analysis/ }).click()
    await expect(page.getByTestId('value-dscr')).toHaveText('Not available yet')
    await scan(page)
  })

  test('metric math popover open', async ({ page }) => {
    await page.goto(`/app/deals/${id}/analysis`)
    await expect(page.getByTestId('value-noi')).toHaveText('$19,536.00')
    await page.getByTestId('math-button-noi').click()
    await expect(page.getByTestId('math-noi')).toBeVisible()
    await scan(page)
  })

  test('top bar and the open + New menu', async ({ page }) => {
    await page.goto('/app')
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await scan(page)
    await page.getByRole('button', { name: '+ New' }).click()
    await expect(page.getByRole('menuitem', { name: 'Deal analysis' })).toBeVisible()
    await scan(page)
    await page.keyboard.press('Escape')
    await expect(page.getByRole('menuitem', { name: 'Deal analysis' })).toHaveCount(0)
    await page.getByRole('button', { name: 'Account' }).click()
    await expect(page.getByRole('menuitem', { name: 'Settings' })).toBeVisible()
    await scan(page)
  })

  test('command palette and shortcut help open', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await page.keyboard.press('ControlOrMeta+k')
    await expect(page.getByRole('dialog', { name: 'Command palette' })).toBeVisible()
    await scan(page)
    await page.keyboard.press('Escape')
    await page.keyboard.press('?')
    await expect(page.getByRole('dialog', { name: 'Keyboard shortcuts' })).toBeVisible()
    await scan(page)
  })

  test('undo toast visible', async ({ page, request }) => {
    const res = await request.post('/api/v1/evaluations', { data: { name: 'A11y toast', address: '3 Oak St' } })
    const toastId = (await res.json()).data.id as string
    await page.goto('/app/deals')
    await page.getByTestId(`archive-${toastId}`).click()
    await expect(page.getByTestId('undo-toast')).toBeVisible()
    await scan(page)
    await page.getByTestId('undo-toast-undo').click() // leave the evaluation active
  })

  test('no horizontal overflow at a narrow width with the tab bar', async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 800 })
    await page.goto(`/app/deals/${id}/history`)
    await expect(page.getByRole('navigation', { name: 'Evaluation sections' })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
  })

  test('canary: axe does flag a real violation', async ({ page }) => {
    await page.goto('/')
    await page.evaluate(() => document.querySelector('main')!.insertAdjacentHTML('beforeend', '<img src="x.png"><button></button>'))
    const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze()
    expect(violations.map((v) => v.id)).toEqual(expect.arrayContaining(['image-alt', 'button-name']))
  })
})

// Phase 10 (REQ-1109): the same axe scan at a narrow and a wide viewport, plus no page-level horizontal scroll.
test.describe('axe at 320px and 1280px', () => {
  let id = ''
  let propId = ''
  let unitId = ''

  test.beforeAll(async ({ request }) => {
    const res = await request.post('/api/v1/evaluations', { data: { name: 'A11y viewport', address: '4 Oak St' } })
    id = (await res.json()).data.id
    propId = (await (await request.post('/api/v1/properties', { data: { name: 'A11y property', address: '7 Elm St' } })).json()).data.id
    unitId = (await (await request.post(`/api/v1/properties/${propId}/units`, { data: { label: 'A1', beds: 2 } })).json()).data.id
    const put = await request.put(`/api/v1/evaluations/${id}`, { data: { expected_revision: 1, inputs: FILLED } })
    expect(put.ok()).toBeTruthy()
  })

  // The populated Compare table must scroll inside its own wrapper, never the page (REQ-1109).
  test('compare results at 320px', async ({ page, request }) => {
    const stamp = Date.now()
    for (const name of [`Cmp A ${stamp}`, `Cmp B ${stamp}`]) {
      const res = await request.post('/api/v1/evaluations', { data: { name, address: '5 Oak St' } })
      const evalId = (await res.json()).data.id as string
      expect((await request.put(`/api/v1/evaluations/${evalId}`, { data: { expected_revision: 1, inputs: FILLED } })).ok()).toBeTruthy()
    }
    await page.setViewportSize({ width: 320, height: 900 })
    await page.goto('/app/deals/compare')
    await page.getByLabel(new RegExp(`Cmp A ${stamp}`)).check()
    await page.getByLabel(new RegExp(`Cmp B ${stamp}`)).check()
    await page.getByRole('button', { name: 'Compare', exact: true }).click()
    await expect(page.locator('.table-wrap table')).toBeVisible()
    await scan(page)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
  })

  // History and Activity render their tables only once a record exists, so save an analysis first (as decision-loop.spec.ts does).
  for (const width of [320, 1280]) {
    test(`history and activity tables at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 })
      await page.goto(`/app/deals/${id}/analysis`)
      await page.getByTestId('save-analysis').click()
      await expect(page.getByTestId('save-analysis-status')).toContainText('Analysis saved.')
      for (const screen of ['history', 'activity']) {
        await page.goto(`/app/deals/${id}/${screen}`)
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
        await expect(page.getByRole('table')).toBeVisible()
        await scan(page)
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
      }
    })
  }

  // Phase 32: unit detail with an active lease, and with the lease edit form open.
  for (const width of [320, 1280]) {
    test(`unit detail with an active lease at ${width}px`, async ({ page, request }) => {
      const p = (await (await request.post('/api/v1/properties', { data: { name: `A11y lease ${width}`, address: '8 Elm St' } })).json()).data
      const u = (await (await request.post(`/api/v1/properties/${p.id}/units`, { data: { label: 'L1' } })).json()).data
      const lease = await request.post(`/api/v1/units/${u.id}/leases`, { data: { tenant_name: 'Pat Tenant', start_on: '2026-12-01', end_on: '2027-11-30', monthly_rent: 1400, security_deposit: 1000 } })
      expect(lease.ok()).toBe(true)
      await page.setViewportSize({ width, height: 900 })
      await page.goto(`/app/listings/${p.id}/units/${u.id}`)
      await expect(page.getByTestId('active-lease')).toContainText('Pat Tenant')
      await scan(page)
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
      await page.getByTestId('edit-lease').click()
      await expect(page.getByTestId('lease-form')).toBeVisible()
      await scan(page)
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
    })
  }

  for (const width of [320, 1280]) {
    for (const [name, path] of [['home', '/app'], ['deals', '/app/deals'], ['compare', '/app/deals/compare'], ['settings', '/app/settings/integrations'], ['market', '/app/market'], ['inbox', '/app/inbox'], ['listings', '/app/listings'], ['property detail', 'PROP:'], ['unit detail', 'UNIT:'], ['property step', 'STEP:property'], ['analysis', 'STEP:analysis']]) {
      test(`${name} at ${width}px`, async ({ page }) => {
        await page.setViewportSize({ width, height: 900 })
        const target = path!.startsWith('STEP:') ? `/app/deals/${id}/${path!.slice(5)}` : path === 'PROP:' ? `/app/listings/${propId}` : path === 'UNIT:' ? `/app/listings/${propId}/units/${unitId}` : path!
        await page.goto(target)
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
        await scan(page)
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
      })
    }
  }
})
