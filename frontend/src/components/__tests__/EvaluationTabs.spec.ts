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
    { path: '/evaluations/:id/history', name: 'evaluation-history', component: Stub },
    { path: '/evaluations/:id/activity', name: 'evaluation-activity', component: Stub },
    { path: '/evaluations/:id/flip', name: 'evaluation-flip', component: Stub },
    { path: '/evaluations/:id/:step', name: 'evaluation', component: Stub },
  ],
})
const render = (current: string) => mount(EvaluationTabs, { props: { current, id: 'e1' }, global: { plugins: [router] } })
const links = (w: ReturnType<typeof render>) => w.findAll('a').map((a) => [a.text(), a.attributes('href'), a.attributes('aria-current')])
afterEach(() => {
  EVALUATION_TABS.splice(3)
})

describe('EvaluationTabs registry (REQ-608)', () => {
  it('keeps the three tabs, order, labels, URLs and aria-current', () => {
    expect(links(render('history'))).toEqual([
      ['Steps', '/evaluations/e1/property', undefined],
      ['History', '/evaluations/e1/history', 'page'],
      ['Activity', '/evaluations/e1/activity', undefined],
    ])
    expect(links(render('steps'))[0]![2]).toBe('page')
    expect(links(render('activity'))[2]![2]).toBe('page')
  })

  it('renders a registered fourth tab with its link and aria-current', () => {
    registerEvaluationTab({ key: 'flip', label: 'Flip', routeName: 'evaluation-flip' })
    expect(links(render('flip'))[3]).toEqual(['Flip', '/evaluations/e1/flip', 'page'])
    expect(links(render('steps'))[3]![2]).toBeUndefined()
  })

  it('wraps instead of overflowing', () => {
    // jsdom has no layout: assert the rule that makes the bar wrap; the e2e a11y spec checks real overflow.
    expect(readFileSync(join(__dirname, '../EvaluationTabs.vue'), 'utf8')).toMatch(/\.tabs ul \{[^}]*flex-wrap: wrap/)
  })
})
