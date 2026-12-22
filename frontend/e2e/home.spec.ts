import { expect, test } from '@playwright/test'

const uid = () => Math.random().toString(36).slice(2, 8)

test('empty state (list endpoint returns nothing)', async ({ page }) => {
  await page.route('**/api/v1/evaluations', (route) =>
    route.fulfill({ json: { success: true, data: { items: [], counts: { total: 0, incomplete: 0 } }, error: null } }),
  )
  await page.goto('/')
  await expect(page.getByRole('link', { name: 'Evaluate a property' })).toBeVisible()
  await expect(page.getByText('No evaluations yet')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Resume evaluation' })).toHaveCount(0)
  await expect(page.getByTestId('count-total')).toHaveText('0')
})

test('backend down shows an error and Retry recovers', async ({ page }) => {
  await page.route('**/api/v1/evaluations', (route) => route.abort())
  await page.goto('/')
  await expect(page.getByRole('alert')).toContainText('Could not reach the server')
  await page.unroute('**/api/v1/evaluations')
  await page.getByRole('button', { name: 'Retry' }).click()
  await expect(page.getByRole('alert')).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Evaluate a property' })).toBeVisible()
})

test('create, resume visibility, and duplicate independence', async ({ page }) => {
  const name = `E2E ${uid()}`
  await page.goto('/evaluate/new')
  await page.getByRole('button', { name: 'Start evaluation' }).click()
  await expect(page.locator('#eval-name-err')).toBeVisible()
  await page.getByLabel('Evaluation name').fill(name)
  await page.getByLabel('Property address').fill('1 Test St')
  await page.getByRole('button', { name: 'Start evaluation' }).click()
  await expect(page).toHaveURL(/\/evaluations\/[^/]+\/property$/)
  const id = page.url().split('/').at(-2)!

  // New evaluation is incomplete: Home offers resume to its current step.
  await page.goto('/')
  const resume = page.getByRole('link', { name: 'Resume evaluation' })
  await expect(resume).toBeVisible()
  // Resume targets the latest incomplete evaluation, which other specs sharing the DB may own.
  await expect(resume).toHaveAttribute('href', /^\/evaluations\/[^/]+\/[a-z]+$/)
  await expect(page.getByRole('link', { name })).toHaveAttribute('href', new RegExp(`^/evaluations/${id}/`))

  // Duplicate from My Properties; copy is a separate record.
  await page.goto('/properties')
  await page.getByRole('button', { name: `Duplicate ${name}`, exact: true }).click()
  await expect(page.getByRole('button', { name: `Duplicate ${name} (copy)` })).toBeVisible()
  const copyHref = await page.getByRole('link', { name: `Resume ${name} (copy)` }).getAttribute('href')
  expect(copyHref).not.toContain(id)

  // Edit the copy through the API; the original must not change.
  const copyId = copyHref!.split('/')[2]
  const copy = await (await page.request.get(`/api/v1/evaluations/${copyId}`)).json()
  const put = await page.request.put(`/api/v1/evaluations/${copyId}`, {
    data: { expected_revision: copy.data.revision, inputs: { purchase_price: 123456 } },
  })
  expect(put.ok()).toBeTruthy()
  const original = await (await page.request.get(`/api/v1/evaluations/${id}`)).json()
  expect(original.data.inputs.purchase_price ?? null).not.toBe(123456)
  expect(original.data.revision).toBe(1)
})
