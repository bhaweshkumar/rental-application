import { expect, test } from '@playwright/test'

// H7 follow-up (F8): Attachments upload and Inspection photo link driven by keyboard only (after focusing the control).
const PNG_B64 = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC'

test('attachments upload and inspection photo link are keyboard operable', async ({ page, request }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const id = (await (await request.post('/api/v1/evaluations', { data: { name: 'F8 kbd', address: '5 Kbd St' } })).json()).data.id as string
  try {
    await page.goto(`/app/deals/${id}/attachments`)
    const input = page.getByLabel(/Add photos or documents/)
    await input.focus()
    await expect(input).toBeFocused()
    await input.setInputFiles({ name: 'kbd.png', mimeType: 'image/png', buffer: Buffer.from(PNG_B64, 'base64') })
    await expect(page.getByTestId('attachments-status')).toHaveText('1 file added.')

    const caption = page.getByLabel('Caption').first()
    await caption.focus()
    await page.keyboard.type('Porch')
    await page.keyboard.press('Tab')
    await page.keyboard.press('Tab')
    await expect(page.getByRole('button', { name: /Save caption and alt text for/ })).toBeFocused()
    await page.keyboard.press('Enter')
    await expect(page.getByTestId('attachments-status')).toHaveText('Caption and alt text saved.')

    await page.goto(`/app/deals/${id}/inspection`)
    await page.getByRole('button', { name: 'Start inspection checklist' }).focus()
    await page.keyboard.press('Enter')
    const link = page.getByRole('button', { name: /^Link photos to/ }).first()
    await link.focus()
    await page.keyboard.press('Enter')
    const dialog = page.getByRole('dialog')
    await expect(dialog).toBeVisible()
    await dialog.getByRole('checkbox').first().focus()
    await page.keyboard.press('Space')
    await expect(dialog.getByRole('checkbox').first()).toBeChecked()
    await page.getByTestId('save-links').focus()
    await page.keyboard.press('Enter')
    await expect(page.locator('.linked img')).toHaveCount(1)
    await expect(link).toBeFocused()
  } finally {
    await request.post(`/api/v1/evaluations/${id}/archive`)
  }
})
