import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

// Phase 29 attachments and inspection (docs/specs/phase-29-attachments-and-inspection-spec.md, REQ-3015 to REQ-3020, NFR-3003).
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']

// A valid 1x1 PNG with a tEXt chunk the server must strip.
const PNG_B64 = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC'
const png = (name: string) => ({ name, mimeType: 'image/png', buffer: Buffer.from(PNG_B64, 'base64') })

async function scan(page: Page) {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze()
  expect(violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([])
}

test('upload photos, checklist, link, compare, delete, axe at 320 and 1280', async ({ page, request }) => {
  const res = await request.post('/api/v1/evaluations', { data: { name: 'Attach journey', address: '1 Oak St' } })
  const id = (await res.json()).data.id as string

  await page.goto(`/app/deals/${id}/attachments`)
  await expect(page.getByRole('heading', { level: 1, name: 'Attachments' })).toBeVisible()
  await expect(page.getByTestId('compare-reason')).toContainText('at least two')
  await page.getByLabel(/Add photos or documents/).setInputFiles([png('before.png'), png('after.png')])
  await expect(page.getByTestId('attachments-status')).toHaveText('2 files added.')
  await expect(page.getByTestId('photo-card')).toHaveCount(2)
  const imgs = page.locator('[data-testid="photo-card"] img')
  await expect(imgs).toHaveCount(2)
  for (const img of await imgs.all()) await expect(img).toHaveAttribute('alt', /Photo of 1 Oak St/)

  await page.getByLabel('Caption').first().fill('Kitchen')
  await page.getByRole('button', { name: /Save caption and alt text for/ }).first().click()
  await expect(page.getByTestId('attachments-status')).toHaveText('Caption and alt text saved.')

  await page.getByLabel('Before', { exact: true }).selectOption({ index: 1 })
  await page.getByLabel('After', { exact: true }).selectOption({ index: 1 })
  await expect(page.getByTestId('compare-message')).toHaveText('Choose two different photos.')
  await page.getByLabel('After', { exact: true }).selectOption({ index: 2 })
  await expect(page.getByTestId('compare')).toContainText('Before')
  await expect(page.getByTestId('compare')).toContainText('After')

  for (const size of [{ width: 320, height: 800 }, { width: 1280, height: 900 }]) {
    await page.setViewportSize(size)
    await scan(page)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  }

  await page.getByRole('link', { name: 'Inspection' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Inspection' })).toBeVisible()
  await page.getByRole('button', { name: 'Start inspection checklist' }).click()
  await expect(page.getByTestId('summary')).toContainText('Unknown (not yet checked) 25')
  await page.getByRole('radiogroup', { name: 'State of Shingles or surface condition' }).getByLabel('Fail').check()
  await expect(page.getByTestId('inspection-status')).toHaveText('Shingles or surface condition: Fail')
  await expect(page.getByTestId('summary')).toContainText('Fail 1')
  await page.getByTestId('failing-list').getByRole('link', { name: 'Shingles or surface condition' }).click()
  await expect(page.locator('fieldset:focus')).toHaveCount(1)
  await page.getByLabel('Note for Shingles or surface condition').fill('Missing shingles')
  await page.getByLabel('Note for Shingles or surface condition').blur()
  await expect(page.getByTestId('inspection-status')).toContainText('Note saved')

  await page.getByRole('button', { name: 'Link photos to Shingles or surface condition' }).click()
  await page.getByRole('dialog').getByRole('checkbox').first().check()
  await page.getByTestId('save-links').click()
  await expect(page.locator('.linked img')).toHaveCount(1)
  await expect(page.getByRole('button', { name: /Unlink photo/ })).toBeVisible()
  for (const size of [{ width: 320, height: 800 }, { width: 1280, height: 900 }]) {
    await page.setViewportSize(size)
    await scan(page)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  }

  await page.getByRole('link', { name: 'Attachments' }).click()
  await page.getByRole('button', { name: 'Delete before.png' }).click()
  await page.getByTestId('confirm-delete').click()
  await expect(page.getByTestId('attachments-status')).toHaveText('File deleted.')
  await expect(page.getByTestId('photo-card')).toHaveCount(1)
  await page.getByRole('link', { name: 'Inspection' }).click()
  await expect(page.locator('.linked img')).toHaveCount(0)
})
