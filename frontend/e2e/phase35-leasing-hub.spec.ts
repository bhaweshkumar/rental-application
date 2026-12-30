import { expect, test, type APIRequestContext } from '@playwright/test'

// Phase 35 (docs/specs/phase-35-leasing-hub-spec.md, REQ-3505): hub journey with two leases, filter, search, open unit, end, Ended filter.
const iso = (offsetDays: number) => {
  const d = new Date()
  d.setDate(d.getDate() + offsetDays)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

test('leasing hub: summary, flag, filter, search, open unit, end, Ended', async ({ page, request }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const tag = `${Date.now()}`
  const propName = `Hub ${tag}`
  const soon = `Soon${tag}`
  const mtm = `Month${tag}`
  const leaseIds: string[] = []
  let propId = ''
  try {
    const post = async (url: string, data: object) => (await (await request.post(url, { data })).json()).data
    propId = (await post('/api/v1/properties', { name: propName, address: '35 Hub Ln' })).id
    const lease = async (label: string, tenant: string, extra: object) => {
      const u = await post(`/api/v1/properties/${propId}/units`, { label })
      const l = await post(`/api/v1/units/${u.id}/leases`, { tenant_name: tenant, start_on: iso(-60), monthly_rent: 1200, security_deposit: 500, ...extra })
      leaseIds.push(l.id)
      return u.id as string
    }
    const soonUnit = await lease('S1', soon, { end_on: iso(10) })
    await lease('M1', mtm, { month_to_month: true })

    await page.goto('/app/leasing')
    await expect(page.getByRole('heading', { name: 'Leasing' })).toBeVisible()
    await expect(page.getByTestId('leasing-summary')).toContainText('Active leases')
    await expect(page.getByTestId('leasing-summary')).toContainText('Expiring in 30 days')
    await page.getByLabel('Search tenant or property').fill(tag)
    await expect(page.getByTestId('leasing-count')).toHaveText('Showing 2 of 2 leases')
    const soonRow = page.getByRole('row').filter({ hasText: soon })
    await expect(soonRow).toContainText(/Ends in (9|10) days/) // server date is UTC, test date is local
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
  } finally {
    // Clean up so the shared DB stays usable: end leftover leases, then archive the property.
    for (const id of leaseIds) await request.post(`/api/v1/leases/${id}/end`, { data: { reason: 'completed' } })
    await archive(request, propId)
  }
})

async function archive(request: APIRequestContext, id: string) {
  await request.post(`/api/v1/properties/${id}/archive`)
}
