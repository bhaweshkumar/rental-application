import { afterAll, beforeAll, describe, expect, it } from 'vitest'

import { addDays, formatDueDate, localStartOfDayUtc, localToday, parseLocalDate } from '../taskDates'

const prior = process.env.TZ
beforeAll(() => { process.env.TZ = 'America/Los_Angeles' })
afterAll(() => { process.env.TZ = prior })

describe('task dates (REQ-2716)', () => {
  it('shows a stored date as the same local day in a negative-offset zone', () => {
    expect(formatDueDate('2026-12-28')).toBe('Dec 28, 2026')
    expect(parseLocalDate('2026-12-28').getDate()).toBe(28)
  })
  it('null is "No due date"', () => expect(formatDueDate(null)).toBe('No due date'))
  it('localToday uses local components, not UTC', () => {
    expect(localToday(new Date(2026, 11, 28, 23, 30))).toBe('2026-12-28')
  })
  it('addDays crosses month and year ends', () => {
    expect(addDays('2026-12-31', 1)).toBe('2027-01-01')
    expect(addDays('2026-12-28', 7)).toBe('2027-01-04')
  })
  it('converts local start of day to a UTC instant with Z', () => {
    expect(localStartOfDayUtc('2026-12-29')).toBe('2026-12-29T08:00:00.000Z')
  })
})
