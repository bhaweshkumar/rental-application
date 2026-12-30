import { beforeEach, describe, expect, it, vi } from 'vitest'

import { NAV_KEY, closed, collapsed, loadNavState, openSection, toggleSection, toggleSidebar } from '../useNavState'

beforeEach(() => {
  localStorage.clear()
  vi.restoreAllMocks()
  loadNavState()
})

describe('useNavState (REQ-1101, REQ-1103)', () => {
  it('defaults to expanded with nothing closed', () => {
    expect(collapsed.value).toBe(false)
    expect(closed.value).toEqual([])
  })

  it('persists sidebar and section toggles as JSON under rental.nav', () => {
    toggleSidebar()
    toggleSection('deals')
    expect(collapsed.value).toBe(true)
    expect(JSON.parse(localStorage.getItem(NAV_KEY)!)).toEqual({ collapsed: true, closed: ['deals'] })
    toggleSection('deals')
    expect(closed.value).toEqual([])
  })

  it('restores saved state on load', () => {
    localStorage.setItem(NAV_KEY, JSON.stringify({ collapsed: true, closed: ['deals'] }))
    loadNavState()
    expect(collapsed.value).toBe(true)
    expect(closed.value).toEqual(['deals'])
  })

  it('falls back to defaults on corrupt JSON or wrong shapes', () => {
    for (const bad of ['{nope', '"x"', '{"collapsed":"yes","closed":"deals"}']) {
      localStorage.setItem(NAV_KEY, bad)
      loadNavState()
      expect(collapsed.value).toBe(false)
      expect(closed.value).toEqual([])
    }
  })

  it('drops stored ids that are not sections with children', () => {
    localStorage.setItem(NAV_KEY, JSON.stringify({ collapsed: false, closed: ['deals', 'gone', 'home'] }))
    loadNavState()
    expect(closed.value).toEqual(['deals'])
  })

  it('keeps working for the session when storage throws', () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    expect(() => toggleSidebar()).not.toThrow()
    expect(collapsed.value).toBe(true)
  })

  it('openSection removes the id from closed', () => {
    toggleSection('deals')
    openSection('deals')
    expect(closed.value).toEqual([])
    openSection('deals')
    expect(closed.value).toEqual([])
  })
})

describe('cross-tab sync', () => {
  it('reloads when another tab writes rental.nav', () => {
    const v = JSON.stringify({ collapsed: true, closed: ['deals'] })
    localStorage.setItem(NAV_KEY, v)
    window.dispatchEvent(new StorageEvent('storage', { key: NAV_KEY, newValue: v }))
    expect(collapsed.value).toBe(true)
    expect(closed.value).toEqual(['deals'])
  })
})
