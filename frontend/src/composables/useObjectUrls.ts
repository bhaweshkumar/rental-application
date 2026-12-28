import { onBeforeUnmount } from 'vue'

import { fetchAttachmentBlob } from '@/api/client'

// D10: images load through fetch and an object URL; every URL is revoked on unmount (REQ-3017).
export function useObjectUrls(dealId: string) {
  const created = new Set<string>()
  const cache = new Map<string, Promise<string>>()
  const load = (attachmentId: string): Promise<string> => {
    let hit = cache.get(attachmentId)
    if (!hit) {
      hit = fetchAttachmentBlob(dealId, attachmentId).then((blob) => {
        const url = URL.createObjectURL(blob)
        created.add(url)
        return url
      })
      hit.catch(() => cache.delete(attachmentId))
      cache.set(attachmentId, hit)
    }
    return hit
  }
  onBeforeUnmount(() => {
    created.forEach((u) => URL.revokeObjectURL(u))
    created.clear()
    cache.clear()
  })
  return { load }
}
