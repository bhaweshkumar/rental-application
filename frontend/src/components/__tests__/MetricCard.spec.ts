import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import MetricCard from '../MetricCard.vue'

const base = { id: 'noi', label: 'NOI', unit: 'per year', explanation: 'x', inputs: 'y' }
const card = (value: string | null) => mount(MetricCard, { props: { ...base, value }, global: { stubs: { RouterLink: true } } })

describe('MetricCard negative tone (REQ-602)', () => {
  it('danger class and minus sign for a negative value', () => {
    const v = card('-$630.05').get('[data-testid="value-noi"]')
    expect(v.classes()).toContain('negative')
    expect(v.text()).toBe('-$630.05')
  })
  it.each(['$0.00', '$19,536.00', null])('no danger class for %s', (val) => {
    expect(card(val).get('[data-testid="value-noi"]').classes()).not.toContain('negative')
  })
})
