import { afterEach, describe, expect, it, vi } from 'vitest'

import {
  LAYOUT_KEY, MAX_NAME, STARS_KEY, VIEWS_KEY, nameError, readLayout, readStars, readViews, writeLayout, writeStars, writeViews,
  type SavedView,
} from '../dealsViews'

const view = (name: string): SavedView => ({ name, search: '', strategy: '', newOnly: false, starredOnly: false, archived: false, layout: 'list' })

afterEach(() => {
  localStorage.clear()
  vi.restoreAllMocks()
})

describe('dealsViews storage (REQ-2105)', () => {
  it('round-trips views, stars and layout', () => {
    expect(writeViews([view('A')])).toBe(true)
    expect(writeStars(['1', '2'])).toBe(true)
    expect(writeLayout('board')).toBe(true)
    expect(readViews()).toEqual([view('A')])
    expect(readStars()).toEqual(['1', '2'])
    expect(readLayout()).toBe('board')
    expect(JSON.parse(localStorage.getItem(VIEWS_KEY)!).version).toBe(1)
  })

  it('reads empty defaults and does not write', () => {
    const set = vi.spyOn(Storage.prototype, 'setItem')
    expect([readViews(), readStars(), readLayout()]).toEqual([[], [], 'list'])
    expect(set).not.toHaveBeenCalled()
  })

  it.each([['not json'], ['{"version":2,"views":[]}'], ['{"views":[]}'], ['[]'], ['null']])('bad data %s reads as empty', (raw) => {
    for (const k of [VIEWS_KEY, STARS_KEY, LAYOUT_KEY]) localStorage.setItem(k, raw)
    expect([readViews(), readStars(), readLayout()]).toEqual([[], [], 'list'])
  })

  it('wrong-shape entries read as empty', () => {
    localStorage.setItem(VIEWS_KEY, JSON.stringify({ version: 1, views: [{ name: 'x' }] }))
    localStorage.setItem(STARS_KEY, JSON.stringify({ version: 1, ids: [1] }))
    localStorage.setItem(LAYOUT_KEY, JSON.stringify({ version: 1, layout: 'grid' }))
    expect([readViews(), readStars(), readLayout()]).toEqual([[], [], 'list'])
  })

  it('throwing storage reads empty and writes return false', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('blocked') })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('quota') })
    expect([readViews(), readStars(), readLayout()]).toEqual([[], [], 'list'])
    expect(writeViews([view('A')])).toBe(false)
  })

  it('validates names: empty, long, duplicate (case-insensitive), rename keeps own', () => {
    const vs = [view('Flip, active')]
    expect(nameError('  ', vs)).toMatch(/Enter/)
    expect(nameError('x'.repeat(MAX_NAME + 1), vs)).toMatch(/at most/)
    expect(nameError('flip, ACTIVE', vs)).toMatch(/already/)
    expect(nameError('flip, active', vs, 'Flip, active')).toBeNull()
    expect(nameError(' New ', vs)).toBeNull()
  })
})
