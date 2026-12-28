import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { afterEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

import { EVALUATION_TABS, registerEvaluationTab } from '@/evaluationTabs'
import EvaluationTabs from '../EvaluationTabs.vue'

const Stub = { template: '<p />' }
const router = createRouter({
  history: createMemoryHistory(),
  routes: [
    { path: '/app/deals/:id/history', name: 'deal-history', component: Stub },
    { path: '/app/deals/:id/activity', name: 'deal-activity', component: Stub },
    { path: '/app/deals/:id/actuals', name: 'deal-actuals', component: Stub },
    { path: '/app/deals/:id/flip', name: 'evaluation-flip', component: Stub },
    { path: '/app/deals/:id/:step', name: 'deal-step', component: Stub },
  ],
})
const render = (current: string) => mount(EvaluationTabs, { props: { current, id: 'e1' }, global: { plugins: [router] } })
const links = (w: ReturnType<typeof render>) => w.findAll('a').map((a) => [a.text(), a.attributes('href'), a.attributes('aria-current')])
afterEach(() => {
  EVALUATION_TABS.splice(4)
})

describe('EvaluationTabs registry (REQ-608)', () => {
  it('keeps the four tabs, order, labels, URLs and aria-current', () => {
    expect(links(render('history'))).toEqual([
      ['Steps', '/app/deals/e1/property', undefined],
      ['History', '/app/deals/e1/history', 'page'],
      ['Activity', '/app/deals/e1/activity', undefined],
      ['Actuals', '/app/deals/e1/actuals', undefined],
    ])
    expect(links(render('steps'))[0]![2]).toBe('page')
    expect(links(render('activity'))[2]![2]).toBe('page')
  })

  it('renders a registered fifth tab with its link and aria-current', () => {
    registerEvaluationTab({ key: 'flip', label: 'Flip', routeName: 'evaluation-flip' })
    expect(links(render('flip'))[4]).toEqual(['Flip', '/app/deals/e1/flip', 'page'])
    expect(links(render('steps'))[4]![2]).toBeUndefined()
  })

  it('hides a tab whose strategies filter excludes the strategy (REQ-1704)', () => {
    registerEvaluationTab({ key: 'flip', label: 'Flip', routeName: 'evaluation-flip', strategies: ['ltr'] })
    const mountFor = (strategy?: string) => mount(EvaluationTabs, { props: { current: 'steps', id: 'e1', strategy }, global: { plugins: [router] } })
    const names = (strategy?: string) => mountFor(strategy).findAll('a').map((a) => a.text())
    expect(names('ltr')).toContain('Flip')
    expect(names('flip')).toEqual(['Steps', 'History', 'Activity', 'Actuals'])
    expect(names('flip')).not.toContain('Flip')
    expect(names('str')).toHaveLength(4)
  })

  it('wraps instead of overflowing', () => {
    // jsdom has no layout: assert the rule that makes the bar wrap; the e2e a11y spec checks real overflow.
    expect(readFileSync(join(__dirname, '../EvaluationTabs.vue'), 'utf8')).toMatch(/\.tabs ul \{[^}]*flex-wrap: wrap/)
  })
})
