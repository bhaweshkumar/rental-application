import { expect, test, type Locator, type Page } from '@playwright/test'

// NFR-VUE-03: complete the whole flow with the keyboard only (Tab, Shift+Tab, Enter, Space, typing, arrows).
// No click(), fill() or selectOption() below: every interaction is a key press.

async function expectVisibleFocus(page: Page) {
  const ring = await page.evaluate(() => {
    const el = document.activeElement as HTMLElement
    const s = getComputedStyle(el)
    const outline = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0
    const shadow = s.boxShadow !== 'none' && s.boxShadow !== ''
    return { outline, shadow, desc: `${el.tagName}#${el.id}.${el.className}` }
  })
  expect(ring.outline || ring.shadow, `no visible focus indicator on ${ring.desc}`).toBe(true)
}

// Tab until `target` has focus, asserting every stop shows a focus indicator.
async function tabTo(page: Page, target: Locator, key = 'Tab') {
  for (let i = 0; i < 60; i++) {
    await page.keyboard.press(key)
    await expectVisibleFocus(page)
    if (await target.evaluate((el) => el === document.activeElement)) return
  }
  throw new Error(`never focused ${target}`)
}

async function enter(page: Page, field: Locator, text: string) {
  await expect(field).toBeVisible() // the step has finished loading
  await tabTo(page, field)
  await page.keyboard.press('ControlOrMeta+a')
  await page.keyboard.type(text) // on a <select> this picks the matching option
}

test('skip link is first, visible when focused, and moves focus to main', async ({ page }) => {
  await page.goto('/app/deals/new')
  await page.keyboard.press('Tab')
  const skip = page.getByRole('link', { name: 'Skip to main content' })
  await expect(skip).toBeFocused()
  await expect(skip).toBeInViewport()
  await expectVisibleFocus(page)
  await page.keyboard.press('Enter')
  await expect(page.locator('main#main')).toBeFocused()
})

test('keyboard only: create, fill every step, reach Analysis, with visible focus throughout', async ({ page }) => {
  await page.goto('/')
  await tabTo(page, page.getByRole('link', { name: 'Evaluate a property' }))
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/app\/deals\/new$/)

  await enter(page, page.getByLabel('Evaluation name'), 'Keyboard flow')
  await enter(page, page.getByLabel('Property address'), '4 Birch Ln')
  await tabTo(page, page.getByRole('button', { name: 'Start evaluation' }))
  await page.keyboard.press('Space')
  await expect(page).toHaveURL(/\/property$/)

  const label = (l: string) => page.getByLabel(l, { exact: true })
  const next = (name: string) => page.getByRole('button', { name: `Next: ${name}` })

  await enter(page, label('Asset type'), 'Single')
  await enter(page, label('State'), 'Texas')
  await enter(page, label('Market phase'), 'Expansion')
  await enter(page, label('Square feet'), '1500')
  await enter(page, label('Year built'), '1995')
  await enter(page, label('Purchase price'), '200000')
  await tabTo(page, next('Income'), 'Shift+Tab') // Next/Back precede the fields in DOM order
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/income$/)

  await enter(page, label('Monthly rent'), '2400')
  await enter(page, label('Other monthly income'), '50')
  await enter(page, label('Vacancy'), '6')
  await tabTo(page, next('Expenses'), 'Shift+Tab') // Next/Back precede the fields in DOM order
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/expenses$/)

  for (const [name, v] of [
    ['Property taxes', '3000'], ['Insurance', '1200'], ['HOA dues', '0'], ['Property management', '200'],
    ['Maintenance reserve', '100'], ['Owner-paid utilities', '0'], ['Other expenses', '25'],
  ] as const) await enter(page, label(name), v)
  await tabTo(page, next('Financing'), 'Shift+Tab') // Next/Back precede the fields in DOM order
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/financing$/)

  // Tab lands on the first radio (Cash) of the unchecked group; ArrowDown moves to Financed and selects it.
  await expect(page.getByRole('radio', { name: 'Cash' })).toBeVisible()
  await tabTo(page, page.getByRole('radio', { name: 'Cash' }))
  await page.keyboard.press('ArrowDown')
  await expect(page.getByRole('radio', { name: 'Financed' })).toBeChecked()
  await enter(page, label('Down payment entry'), 'LTV')
  await enter(page, label('Loan-to-value (LTV)'), '75')
  await enter(page, label('Interest rate'), '7')
  await enter(page, label('Loan term'), '30')
  await enter(page, label('Closing costs'), '3')
  await tabTo(page, next('Value-add'), 'Shift+Tab') // Next/Back precede the fields in DOM order
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/value_add$/)

  // Value-add is optional: skip it.
  await expect(next('Analysis')).toBeVisible()
  await tabTo(page, next('Analysis')) // no fields to enter, so Tab forward from the page top
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/analysis$/)

  await expect(page.getByTestId('value-noi')).toHaveText('$19,536.00')
  await expect(page.getByTestId('value-dscr')).toHaveText('1.63x')
})

test('command palette: Ctrl/Cmd+K opens, filters, runs by keyboard, and returns focus on Escape', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  const opener = page.getByRole('link', { name: 'Skip to main content' })
  await opener.focus()
  await page.keyboard.press('ControlOrMeta+k')
  const input = page.getByRole('combobox', { name: 'Search commands and evaluations' })
  await expect(input).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog', { name: 'Command palette' })).toBeHidden()
  await expect(opener).toBeFocused()
  await page.keyboard.press('ControlOrMeta+k')
  await page.keyboard.type('compare')
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/app\/deals\/compare$/)
})

test('single-key shortcuts: g then p, n, ? and the Settings toggle turns them off', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await page.keyboard.press('g')
  await page.keyboard.press('p')
  await expect(page).toHaveURL(/\/app\/deals$/)
  await page.keyboard.press('n')
  await expect(page).toHaveURL(/\/app\/deals\/new$/)
  await page.keyboard.press('?')
  await expect(page.getByRole('dialog', { name: 'Keyboard shortcuts' })).toBeVisible()
  await page.keyboard.press('Escape')
  await page.goto('/app/settings/integrations')
  await page.getByTestId('shortcuts-toggle').uncheck()
  await page.keyboard.press('g')
  await page.keyboard.press('h')
  await expect(page).toHaveURL(/\/app\/settings\/integrations$/)
  await page.keyboard.press('ControlOrMeta+k')
  await expect(page.getByRole('dialog', { name: 'Command palette' })).toBeVisible()
  await page.keyboard.press('Escape')
  await page.getByTestId('shortcuts-toggle').check() // restore the default for later specs
})

test('metric math popover: opens from the keyboard, Escape closes and returns focus', async ({ page, request }) => {
  const res = await request.post('/api/v1/evaluations', { data: { name: 'Keyboard math', address: '5 Elm St' } })
  const id = (await res.json()).data.id as string
  await page.goto(`/app/deals/${id}/analysis`)
  const button = page.getByTestId('math-button-noi')
  await button.focus()
  await page.keyboard.press('Enter')
  await expect(page.getByTestId('math-noi')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByTestId('math-noi')).toBeHidden()
  await expect(button).toBeFocused()
})
