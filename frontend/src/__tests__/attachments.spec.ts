import { describe, expect, it } from 'vitest'

import { ApiError } from '@/api/client'
import { ACCEPT, attachmentErrorMessage, compareStatus, orientationTransform } from '@/attachments'

describe('attachments helpers (REQ-3015, REQ-3017, REQ-3019)', () => {
  it('accept list matches the server types', () => {
    expect(ACCEPT.split(',')).toEqual(['image/jpeg', 'image/png', 'application/pdf'])
  })

  it('maps server codes to fixed messages', () => {
    const e = (code: string, status = 400) => new ApiError(status, code, 'raw server text')
    expect(attachmentErrorMessage(e('unsupported_type', 415))).toBe('Only JPEG, PNG and PDF files are accepted.')
    expect(attachmentErrorMessage(e('file_too_large', 413))).toContain('15 MiB')
    expect(attachmentErrorMessage(e('deal_quota_exceeded', 413))).toContain('200 MiB')
    expect(attachmentErrorMessage(e('too_many_files', 409))).toContain('25')
    expect(attachmentErrorMessage(e('storage_full', 507))).toContain('disk space')
    expect(attachmentErrorMessage(e('file_missing', 410))).toContain('missing from disk')
    expect(attachmentErrorMessage(e('SOMETHING_ELSE', 500))).toBe('Something went wrong. Try again.')
    expect(attachmentErrorMessage(new ApiError(0, 'NETWORK', 'Could not reach the server.'))).toBe('Could not reach the server.')
    expect(attachmentErrorMessage(new Error('x'))).toBe('Something went wrong. Try again.')
  })

  it('applies the CSS rotation for each EXIF orientation', () => {
    expect(orientationTransform(null)).toBe('none')
    expect(orientationTransform(1)).toBe('none')
    expect(orientationTransform(6)).toBe('rotate(90deg)')
    expect(orientationTransform(3)).toBe('rotate(180deg)')
    expect(orientationTransform(8)).toBe('rotate(270deg)')
    expect(orientationTransform(2)).toBe('scaleX(-1)')
  })

  it('compare needs two different images', () => {
    expect(compareStatus(1, '', '').ok).toBe(false)
    expect(compareStatus(1, '', '').message).toContain('at least two')
    expect(compareStatus(3, 'a', '').message).toContain('Choose')
    expect(compareStatus(3, 'a', 'a')).toEqual({ ok: false, message: 'Choose two different photos.' })
    expect(compareStatus(3, 'a', 'b')).toEqual({ ok: true, message: '' })
  })
})
