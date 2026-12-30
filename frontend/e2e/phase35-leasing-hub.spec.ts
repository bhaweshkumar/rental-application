import { expect, test, type APIRequestContext } from '@playwright/test'

// Phase 35 (docs/specs/phase-35-leasing-hub-spec.md, REQ-3505): hub journey with two leases, filter, search, open unit, end, Ended filter.
// Backend uses the UTC date, so build every date from one UTC base captured per test.
const iso = (base: Date, offsetDays: number) => new Date(base.getTime() + offsetDays * 86400000).toISOString().slice(0, 10)

test('leasing hub: summary, flag, filter, search, open unit, end, Ended', async ({ page, request }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const base = new Date()
  const tag = `${Date.now()}`
  const propName = `Hub ${tag}`
  const soon = `Soon${tag}`
  const mtm = `Month${tag}`
  const leaseIds: string[] = []
  let propId = ''
  try {
    const post = async (url: string, data: object) => (await (await request.post(url, { data })).json()).data
    const summary = async () => (await (await request.get('/api/v1/leases/summary')).json()).data
    const before = await summary()
    propId = (await post('/api/v1/properties', { name: propName, address: '35 Hub Ln' })).id
    const lease = async (label: string, tenant: string, extra: object) => {
      const u = await post(`/api/v1/properties/${propId}/units`, { label })
      const l = await post(`/api/v1/units/${u.id}/leases`, { tenant_name: tenant, start_on: iso(base, -60), monthly_rent: 1200, security_deposit: 500, ...extra })
      leaseIds.push(l.id)
      return u.id as string
    }
    const soonUnit = await lease('S1', soon, { end_on: iso(base, 10) })
    await lease('M1', mtm, { month_to_month: true })

    await page.goto('/app/leasing')
    await expect(page.getByRole('heading', { name: 'Leasing' })).toBeVisible()
    const tile = (label: string) => page.getByTestId('leasing-summary').locator('article', { hasText: label }).locator('.kpi-value')
    await expect(tile('Active leases')).toHaveText(String(before.active + 2))
    await expect(tile('Expiring in 30 days')).toHaveText(String(before.expiring_30 + 1))
    await page.getByLabel('Search tenant or property').fill(tag)
    await expect(page.getByTestId('leasing-count')).toHaveText('Showing 2 of 2 leases')
    const soonRow = page.getByRole('row').filter({ hasText: soon })
    await expect(soonRow).toContainText('Ends in 10 days')
    await expect(page.getByRole('row').filter({ hasText: mtm })).toContainText('Month-to-month')

    await page.getByLabel('Expiring').selectOption('30')
    await expect(page.getByTestId('leasing-count')).toHaveText('Showing 1 of 1 leases')
    await expect(page.getByRole('row').filter({ hasText: mtm })).toHaveCount(0)
    await page.getByLabel('Expiring').selectOption('')
    await page.getByLabel('Search tenant or property').fill(mtm)
    await expect(page.getByTestId('leasing-count')).toHaveText('Showing 1 of 1 leases')
    await page.getByLabel('Search tenant or property').fill(soon)
    await expect(page.getByTestId('leasing-count')).toHaveText('Showing 1 of 1 leases')

    await soonRow.getByRole('link', { name: `${propName}, S1` }).click()
    await expect(page).toHaveURL(new RegExp(`/app/listings/${propId}/units/${soonUnit}`))
    await page.getByTestId('end-lease').click()
    await page.getByTestId('end-lease-confirm').click()
    await expect(page.getByTestId('unit-status')).toHaveText('Vacant')

    await page.goto('/app/leasing')
    await page.getByLabel('Search tenant or property').fill(soon)
    await page.getByLabel('Status').selectOption('ended')
    await expect(page.getByRole('row').filter({ hasText: soon })).toContainText('Ended')
    await page.getByLabel('Status').selectOption('active')
    await expect(page.getByRole('row').filter({ hasText: soon })).toHaveCount(0)
  } finally {
    // Clean up so the shared DB stays usable: end leftover leases, then archive the property.
    for (const id of leaseIds) await request.post(`/api/v1/leases/${id}/end`, { data: { reason: 'completed' } })
    expect((await archive(request, propId)).ok()).toBeTruthy()
  }
})

async function archive(request: APIRequestContext, id: string) {
  return request.post(`/api/v1/properties/${id}/archive`)
}
