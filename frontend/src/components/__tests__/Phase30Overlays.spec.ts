import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const src = (n: string) => readFileSync(`${process.cwd()}/src/components/${n}.vue`, 'utf8')

describe('Phase 30 overlay styling', () => {
  it('ModalDialog panel uses card radius, card padding and the overlay shadow, with no literal radius', () => {
    const css = src('ModalDialog')
    expect(css).toContain('var(--radius-card)')
    expect(css).toContain('var(--card-padding)')
    expect(css).toContain('var(--shadow-overlay)')
    expect(css).not.toMatch(/border-radius:\s*\d+px/)
  })

  it('UndoToast button reaches control height and the toast uses the card radius', () => {
    const css = src('UndoToast')
    expect(css).toContain('var(--control-height)')
    expect(css).toContain('var(--radius-card)')
  })
})
