import { ref } from 'vue'
import { defineStore } from 'pinia'

import { ApiError, getLeadNotifications, markAllLeadsSeen, markLeadSeen, type EvaluationDetail } from '@/api/client'

const POLL_MS = 60_000
const visible = () => document.visibilityState !== 'hidden'

// Unread-lead count for the nav badge (REQ-545). Polls only while the tab is visible and
// stops for good after a 401 or 403 (hosted mode or an expired credential).
export const useLeadNotificationsStore = defineStore('leadNotifications', () => {
  const unread = ref(0)
  const announcement = ref('')
  const stopped = ref(false)
  let loaded = false
  let timer: ReturnType<typeof setInterval> | null = null
  let running = false
  let seq = 0

  async function refresh() {
    if (stopped.value) return
    const mine = ++seq
    try {
      const { unread: next } = await getLeadNotifications()
      if (mine !== seq) return // a newer request superseded this one
      const gained = next - unread.value
      announcement.value = loaded && gained > 0 ? `${gained} new ${gained === 1 ? 'lead' : 'leads'}` : ''
      unread.value = next
      loaded = true
    } catch (e) {
      // A failed poll keeps the last count and shows nothing.
      if (e instanceof ApiError && (e.status === 401 || e.status === 403)) {
        stopped.value = true
        clearTimer()
      }
    }
  }

  function clearTimer() {
    if (timer !== null) clearInterval(timer)
    timer = null
  }
  function schedule() {
    clearTimer()
    if (!stopped.value && visible()) timer = setInterval(refresh, POLL_MS)
  }
  function onVisibility() {
    if (!visible()) return clearTimer()
    void refresh()
    schedule()
  }

  function start() {
    if (running) return
    running = true
    stopped.value = false // a remount retries after an earlier 401/403
    document.addEventListener('visibilitychange', onVisibility)
    if (visible()) void refresh()
    schedule()
  }
  function stop() {
    running = false
    document.removeEventListener('visibilitychange', onVisibility)
    clearTimer()
  }

  // REQ-546: opening an unread active lead marks it seen; never throws, never blocks the page.
  const opening = new Set<string>()
  async function markOpened(d: Pick<EvaluationDetail, 'id' | 'archived' | 'inputs'>) {
    const lead = d.inputs?.lead as { seen_at?: string } | undefined
    if (!lead || lead.seen_at || d.archived || opening.has(d.id)) return
    opening.add(d.id)
    try {
      await markLeadSeen(d.id)
      await refresh()
    } catch {
      // The lead stays unread.
    } finally {
      opening.delete(d.id)
    }
  }

  async function markAllSeen(): Promise<{ marked: number; failed: number }> {
    const { marked, failed } = await markAllLeadsSeen()
    await refresh()
    return { marked, failed: failed ?? 0 }
  }

  return { unread, announcement, stopped, refresh, start, stop, markOpened, markAllSeen }
})
