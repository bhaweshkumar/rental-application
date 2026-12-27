import { describe, expect, it } from 'vitest'

import { parseShorthand } from '@/shorthand'

describe('parseShorthand (REQ-603)', () => {
  it.each([
    ['250k', '250000'],
    ['1.2m', '1200000'],
    ['1.1m', '1100000'],
    ['.5k', '500'],
    ['250K', '250000'],
    ['$1,250k', '1250000'],
    ['-5k', '-5000'],
    ['1.2345k', '1234.5'],
    ['0.0001m', '100'],
    ['0k', '0'],
  ])('%s -> %s', (input, out) => expect(parseShorthand(input)).toBe(out))

  it.each(['1k1', '12kk', '', '250', 'k', '.k', '5x', '1.2.3k'])('rejects %j', (input) => {
    expect(parseShorthand(input)).toBeNull()
  })
})
