import { readFileSync } from 'node:fs'
import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'
import { describe, expect, it } from 'vitest'

import ModulePlaceholderView from '@/views/ModulePlaceholderView.vue'
import NotFoundView from '@/views/NotFoundView.vue'

const src = (n: string) => readFileSync(`${process.cwd()}/src/${n}`, 'utf8')

describe('Phase 30 shell styling', () => {
  it('shell, tabs and step nav read tokens, with no literal hex colors', () => {
    for (const f of ['components/AppShell.vue', 'components/EvaluationTabs.vue', 'components/StepNav.vue']) {
      const style = /<style[^>]*>([\s\S]*?)<\/style>/.exec(src(f))![1]!
      expect(`${f}: ${style}`).not.toMatch(/#[0-9a-fA-F]{3,6}\b/)
    }
    expect(src('components/AppShell.vue')).toContain('var(--space-8)')
    expect(src('components/EvaluationTabs.vue')).toContain('var(--control-height)')
    expect(src('components/StepNav.vue')).toContain('var(--radius)')
  })

  it('placeholder and not-found views use the EmptyState and keep their h1', async () => {
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: ModulePlaceholderView, meta: { title: 'Leasing' } }] })
    await router.push('/')
    const p = mount(ModulePlaceholderView, { global: { plugins: [router, createPinia(), PrimeVue] } })
    expect(p.find('h1').text()).toBe('Leasing')
    expect(p.find('[data-testid="module-placeholder"]').text()).toContain('Coming soon')
    expect(p.text().match(/Coming soon/g)).toHaveLength(1)
    expect(p.find('.empty-state').exists()).toBe(true)
    const n = mount(NotFoundView, { global: { plugins: [router, PrimeVue] } })
    expect(n.find('h1').text()).toBe('Page not found')
    expect(n.find('.empty-state').exists()).toBe(true)
  })

  it('link-buttons are not underlined, h1 uses the 2xl step and top bar buttons reach control height', () => {
    const base = src('assets/base.css')
    expect(base).toMatch(/a\.p-button[^{]*\{[^}]*text-decoration:\s*none/)
    expect(base).toMatch(/h1\s*\{[^}]*font-size:\s*var\(--text-2xl\)/)
    expect(src('components/TopBar.vue')).toMatch(/\.tb-btn\s*\{[^}]*min-height:\s*var\(--control-height\)/)
  })
})
