import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'

import StrategyPicker from '../StrategyPicker.vue'

const strategies = [
  { name: 'ltr', label: 'Long-term rental', enabled: true },
  { name: 'flip', label: 'Flip', enabled: false },
  { name: 'wholesale', label: 'Wholesale', enabled: false },
  { name: 'str', label: 'Short-term rental', enabled: false },
]
const render = (modelValue = 'ltr') => mount(StrategyPicker, { props: { strategies, modelValue } })

describe('StrategyPicker', () => {
  it('shows four cards, one enabled and selected', () => {
    const cards = render().findAll('[role=radio]')
    expect(cards).toHaveLength(4)
    expect(cards.map((c) => c.attributes('aria-checked'))).toEqual(['true', 'false', 'false', 'false'])
    expect(cards.map((c) => c.attributes('aria-disabled'))).toEqual([undefined, 'true', 'true', 'true'])
  })

  it('disabled cards are focusable, named "Coming soon", and cannot be selected', async () => {
    const wrapper = render()
    const flip = wrapper.findAll('[role=radio]')[1]!
    expect(flip.attributes('tabindex')).not.toBe('-1')
    expect(flip.attributes('disabled')).toBeUndefined()
    expect(flip.text()).toContain('Coming soon')
    await flip.trigger('click')
    await flip.trigger('keydown', { key: 'Enter' })
    await flip.trigger('keydown', { key: ' ' })
    expect(wrapper.emitted('update:modelValue')).toBeUndefined()
  })

  it('selects an enabled card by click and keyboard', async () => {
    const wrapper = mount(StrategyPicker, {
      props: { strategies: strategies.map((s) => (s.name === 'flip' ? { ...s, enabled: true } : s)), modelValue: 'ltr' },
    })
    const flip = wrapper.findAll('[role=radio]')[1]!
    await flip.trigger('click')
    expect(wrapper.emitted('update:modelValue')).toEqual([['flip']])
  })
})

describe('StrategyPicker (REQ-1403)', () => {
  it('selects by Enter and Space and shows the check mark only on the selected card', async () => {
    const all = strategies.map((s) => ({ ...s, enabled: true }))
    const wrapper = mount(StrategyPicker, { props: { strategies: all, modelValue: 'ltr' } })
    const cards = wrapper.findAll('[role=radio]')
    await cards[1]!.trigger('keydown', { key: 'Enter' })
    await cards[2]!.trigger('keydown', { key: ' ' })
    expect(wrapper.emitted('update:modelValue')).toEqual([['flip'], ['wholesale']])
    expect(cards.map((c) => c.find('.check').exists())).toEqual([true, false, false, false])
    expect(wrapper.get('.check').attributes('aria-hidden')).toBe('true')
  })
})
