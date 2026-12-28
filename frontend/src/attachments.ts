import { ApiError } from '@/api/client'

// REQ-3015: the accept list matches the server's allowed types (D3).
export const ACCEPT = 'image/jpeg,image/png,application/pdf'
export const MAX_ITEM_PHOTOS = 5

const MESSAGES: Record<string, string> = {
  unsupported_type: 'Only JPEG, PNG and PDF files are accepted.',
  file_too_large: 'A file can be at most 15 MiB.',
  too_many_files: 'A deal holds at most 25 files.',
  deal_quota_exceeded: 'A deal holds at most 200 MiB of files.',
  invalid_file: 'The image could not be read. Try another file.',
  deal_archived: 'This deal is archived.',
  storage_full: 'Not enough disk space. Free some space and try again.',
  storage_error: 'The file could not be saved.',
  storage_unsafe: 'The attachments folder is not safe to use.',
  file_missing: 'This file is missing from disk. Delete this entry or upload it again.',
}

export const attachmentErrorMessage = (e: unknown, fallback = 'Something went wrong. Try again.') =>
  e instanceof ApiError ? (MESSAGES[e.code] ?? (e.status === 0 ? e.message : fallback)) : fallback

// EXIF orientation 1 to 8 as a CSS transform; the server strips EXIF, so the browser does not rotate on its own (D8).
const ORIENTATION: Record<number, string> = {
  2: 'scaleX(-1)', 3: 'rotate(180deg)', 4: 'scaleY(-1)',
  5: 'rotate(90deg) scaleX(-1)', 6: 'rotate(90deg)', 7: 'rotate(270deg) scaleX(-1)', 8: 'rotate(270deg)',
}
export const orientationTransform = (o: number | null | undefined) => (o ? (ORIENTATION[o] ?? 'none') : 'none')

export interface Compare { ok: boolean; message: string }
/** REQ-3019: the compare pair needs two different images. */
export function compareStatus(imageCount: number, before: string, after: string): Compare {
  if (imageCount < 2) return { ok: false, message: 'Add at least two photos to compare them.' }
  if (!before || !after) return { ok: false, message: 'Choose a Before and an After photo.' }
  if (before === after) return { ok: false, message: 'Choose two different photos.' }
  return { ok: true, message: '' }
}

export const formatBytes = (n: number) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MiB` : `${Math.max(1, Math.round(n / 1024))} KiB`)

export const STATE_LABEL = { pass: 'Pass', fail: 'Fail', unknown: 'Unknown' } as const
export const STATE_ICON = { pass: '✓', fail: '✗', unknown: '?' } as const
