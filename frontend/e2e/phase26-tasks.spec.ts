import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

// Phase 26 (docs/specs/phase-26-tasks-and-inbox-spec.md): add a task, see it in the Inbox, snooze, complete; axe.
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']

test('task journey and Inbox axe', async ({ page, request }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const created = await request.post('/api/v1/evaluations', { data: { name: 'Task Deal', address: '1 Task St' } })
  const id = (await created.json()).data.id as string

  await page.goto(`/app/deals/${id}/property`)
  await page.getByLabel('Task title').fill('Request rent roll')
  await page.getByLabel('Task title').press('Enter')
  const today = new Date()
  const iso = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`
  await expect(page.getByTestId('tasks-panel').getByText('Request rent roll')).toBeVisible()
  // give it a due date of today through Edit
  await page.getByRole('button', { name: 'Edit Request rent roll' }).click()
  await page.getByLabel('Due date').last().fill(iso)
  await page.getByRole('button', { name: 'Save Request rent roll' }).click()

  await page.goto('/app/inbox')
  await expect(page.getByRole('heading', { level: 2, name: 'Due today' })).toBeVisible()
  const results = await new AxeBuilder({ page }).withTags(TAGS).analyze()
  expect(results.violations.filter((v) => v.impact === 'serious' || v.impact === 'critical')).toEqual([])

  await page.getByRole('button', { name: 'Snooze Request rent roll' }).click()
  await page.getByRole('button', { name: 'Tomorrow for Request rent roll' }).click()
  await expect(page.getByRole('heading', { level: 2, name: 'Snoozed' })).toBeVisible()
  await expect(page.getByRole('heading', { level: 2, name: 'Due today' })).toHaveCount(0)

  await page.getByRole('button', { name: 'Complete Request rent roll' }).click()
  await expect(page.getByText('Nothing to follow up.')).toBeVisible()
  await expect(page.getByRole('heading', { level: 1, name: 'Inbox' })).toBeFocused()
})
