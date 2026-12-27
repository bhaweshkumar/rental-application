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

describe('MetricCard show the math (REQ-607)', () => {
  const ids = ['noi', 'cap_rate', 'cash_on_cash_return', 'dscr', 'monthly_cash_flow', 'total_cash_required', 'effective_gross_income', 'annual_operating_expenses', 'monthly_payment', 'annual_debt_service', 'loan_amount', 'down_payment', 'closing_costs']
  const mk = (id: string, extra: Record<string, unknown> = {}) =>
    mount(MetricCard, { props: { ...base, id, value: '$1.00', ...extra }, attachTo: document.body, global: { stubs: { RouterLink: { props: ['to'], template: '<a class="rl"><slot /></a>' } } } })

  it.each(ids)('has a formula for %s', async (id) => {
    const w = mk(id)
    await w.get(`[data-testid="math-button-${id}"]`).trigger('click')
    expect(w.get(`[data-testid="math-${id}"]`).text()).toMatch(/Formula: .+\./)
  })

  it('opens with aria-expanded/controls and shows driven-by, explanation, estimate note', async () => {
    const w = mk('noi')
    const b = w.get('button')
    expect(b.attributes('aria-expanded')).toBe('false')
    expect(b.attributes('aria-label')).toBe('Show the math for NOI')
    await b.trigger('click')
    expect(b.attributes('aria-expanded')).toBe('true')
    const panel = w.get(`#${b.attributes('aria-controls')}`)
    expect(panel.text()).toContain('Driven by: y')
    expect(panel.text()).toContain('estimates for decision support')
  })

  it('Escape closes and returns focus to the button', async () => {
    const w = mk('noi')
    const b = w.get('button')
    await b.trigger('click')
    await w.get('[data-testid="math-noi"]').trigger('keydown', { key: 'Escape' })
    expect(w.find('[data-testid="math-noi"]').exists()).toBe(false)
    expect(document.activeElement).toBe(b.element)
  })

  it('lists missing inputs with links when the value is null', async () => {
    const missing = [{ label: 'Monthly rent (Income)', to: { name: 'deal-step', params: { id: '1', step: 'income' } } }]
    const w = mk('noi', { value: null, missing })
    await w.get('button').trigger('click')
    expect(w.get('[data-testid="math-noi"] .rl').text()).toBe('Monthly rent (Income)')
  })

  it('has no button for an id without a formula, and closed text is unchanged', () => {
    expect(mk('unknown_metric').find('button').exists()).toBe(false)
    const w = mk('noi')
    expect(w.text()).toBe('NOI (per year)$1.00xDriven by: y')
  })
})

describe('MetricCard composes KpiTile', () => {
  it('renders a KpiTile article that keeps ids, test ids and text', () => {
    const w = card('$5.00')
    expect(w.get('article').classes()).toEqual(expect.arrayContaining(['kpi-tile', 'metric-card']))
    expect(w.get('article').attributes('data-testid')).toBe('metric-noi')
    expect(w.get('h3').attributes('id')).toBe('m-noi-h')
    expect(card(null).get('[data-testid="value-noi"]').text()).toBe('Not available yet')
  })
})
