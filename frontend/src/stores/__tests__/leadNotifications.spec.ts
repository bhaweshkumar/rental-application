import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import { ApiError } from '@/api/client'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getLeadNotifications: vi.fn<typeof import('@/api/client').getLeadNotifications>(),
  markLeadSeen: vi.fn<typeof import('@/api/client').markLeadSeen>(),
  markAllLeadsSeen: vi.fn<typeof import('@/api/client').markAllLeadsSeen>(),
}))
import { getLeadNotifications, markAllLeadsSeen, markLeadSeen } from '@/api/client'
import { useLeadNotificationsStore } from '../leadNotifications'

const get = vi.mocked(getLeadNotifications)
const setHidden = (hidden: boolean) => {
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => (hidden ? 'hidden' : 'visible') })
  document.dispatchEvent(new Event('visibilitychange'))
}

beforeEach(() => {
  vi.useFakeTimers()
  setActivePinia(createPinia())
  vi.resetAllMocks()
  setHidden(false)
})
afterEach(() => vi.useRealTimers())

describe('leadNotifications store', () => {
  it('loads on start, polls every 60s, stops on stop()', async () => {
    get.mockResolvedValue({ unread: 2 })
    const s = useLeadNotificationsStore()
    s.start()
    await vi.advanceTimersByTimeAsync(0)
    expect(s.unread).toBe(2)
    expect(get).toHaveBeenCalledTimes(1)
    await vi.advanceTimersByTimeAsync(60_000)
    expect(get).toHaveBeenCalledTimes(2)
    s.stop()
    await vi.advanceTimersByTimeAsync(120_000)
    expect(get).toHaveBeenCalledTimes(2)
  })

  it('pauses while hidden and refreshes when visible again', async () => {
    get.mockResolvedValue({ unread: 0 })
    const s = useLeadNotificationsStore()
    s.start()
    await vi.advanceTimersByTimeAsync(0)
    setHidden(true)
    await vi.advanceTimersByTimeAsync(180_000)
    expect(get).toHaveBeenCalledTimes(1)
    setHidden(false)
    await vi.advanceTimersByTimeAsync(0)
    expect(get).toHaveBeenCalledTimes(2)
    await vi.advanceTimersByTimeAsync(60_000)
    expect(get).toHaveBeenCalledTimes(3)
    s.stop()
  })

  it('announces only increases after the first load', async () => {
    get.mockResolvedValueOnce({ unread: 2 }).mockResolvedValueOnce({ unread: 3 }).mockResolvedValueOnce({ unread: 1 })
    const s = useLeadNotificationsStore()
    await s.refresh()
    expect(s.announcement).toBe('')
    await s.refresh()
    expect(s.announcement).toBe('1 new lead')
    await s.refresh()
    expect(s.unread).toBe(1)
    expect(s.announcement).toBe('')
  })

  it('keeps the last count on a failed poll', async () => {
    get.mockResolvedValueOnce({ unread: 4 }).mockRejectedValueOnce(new ApiError(500, 'X', 'x'))
    const s = useLeadNotificationsStore()
    await s.refresh()
    await s.refresh()
    expect(s.unread).toBe(4)
  })

  it.each([401, 403])('stops polling after %i', async (status) => {
    get.mockRejectedValue(new ApiError(status, 'AUTH', 'no'))
    const s = useLeadNotificationsStore()
    s.start()
    await vi.advanceTimersByTimeAsync(0)
    expect(s.stopped).toBe(true)
    await vi.advanceTimersByTimeAsync(300_000)
    setHidden(true)
    setHidden(false)
    await vi.advanceTimersByTimeAsync(0)
    expect(get).toHaveBeenCalledTimes(1)
    s.stop()
  })

  it('open-to-clear marks an unread active lead once, then refreshes; failure is swallowed', async () => {
    get.mockResolvedValue({ unread: 0 })
    vi.mocked(markLeadSeen).mockResolvedValue({ seen_at: 'z' })
    const s = useLeadNotificationsStore()
    const d = { id: 'e1', archived: false, inputs: { lead: { received_at: 'r' } } } as never
    await s.markOpened(d)
    expect(markLeadSeen).toHaveBeenCalledTimes(1)
    expect(get).toHaveBeenCalledTimes(1)
    await s.markOpened({ id: 'e2', archived: true, inputs: { lead: {} } } as never)
    await s.markOpened({ id: 'e3', inputs: {} } as never)
    await s.markOpened({ id: 'e4', inputs: { lead: { seen_at: 's' } } } as never)
    expect(markLeadSeen).toHaveBeenCalledTimes(1)
    vi.mocked(markLeadSeen).mockRejectedValue(new ApiError(500, 'X', 'x'))
    await expect(s.markOpened({ id: 'e5', inputs: { lead: {} } } as never)).resolves.toBeUndefined()
  })

  it('markAllSeen returns the count and refreshes', async () => {
    vi.mocked(markAllLeadsSeen).mockResolvedValue({ marked: 3 })
    get.mockResolvedValue({ unread: 0 })
    const s = useLeadNotificationsStore()
    expect(await s.markAllSeen()).toEqual({ marked: 3, failed: 0 })
    expect(s.unread).toBe(0)
  })

  it('ignores a stale response that lands after a newer one', async () => {
    let slow!: (v: { unread: number }) => void
    get.mockReturnValueOnce(new Promise((r) => (slow = r))).mockResolvedValueOnce({ unread: 5 })
    const s = useLeadNotificationsStore()
    const first = s.refresh()
    await s.refresh()
    slow({ unread: 1 })
    await first
    expect(s.unread).toBe(5)
    expect(s.announcement).toBe('')
  })

  it('start() after a 401 retries (stopped resets)', async () => {
    get.mockRejectedValueOnce(new ApiError(401, 'A', 'a')).mockResolvedValue({ unread: 2 })
    const s = useLeadNotificationsStore()
    s.start()
    await vi.advanceTimersByTimeAsync(0)
    expect(s.stopped).toBe(true)
    s.stop()
    s.start()
    await vi.advanceTimersByTimeAsync(0)
    expect(s.stopped).toBe(false)
    expect(s.unread).toBe(2)
    s.stop()
  })
})
