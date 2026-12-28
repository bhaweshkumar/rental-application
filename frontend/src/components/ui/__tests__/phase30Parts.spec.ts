import { readFileSync } from 'node:fs'
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import PageHeader from '../../PageHeader.vue'
import DataToolbar from '../DataToolbar.vue'
import EmptyState from '../EmptyState.vue'

const source = (rel: string) => readFileSync(`${process.cwd()}/src/components/${rel}.vue`, 'utf8')

describe('Phase 30 shared parts', () => {
  it('PageHeader shows an optional description under the title and keeps the test id', () => {
    const w = mount(PageHeader, { props: { title: 'Deals', description: 'All saved analyses' } })
    expect(w.find('[data-testid="page-title"]').text()).toBe('Deals')
    expect(w.find('.page-description').text()).toBe('All saved analyses')
    expect(mount(PageHeader, { props: { title: 'Deals' } }).find('.page-description').exists()).toBe(false)
  })

  it('EmptyState renders title, optional description and an action slot', () => {
    const w = mount(EmptyState, { props: { title: 'No deals yet', description: 'Start one' }, slots: { action: '<button>New</button>' } })
    expect(w.text()).toContain('No deals yet')
    expect(w.find('.empty-description').text()).toBe('Start one')
    expect(w.find('button').text()).toBe('New')
    expect(w.attributes('role')).toBeUndefined()
    expect(mount(EmptyState, { props: { title: 't', status: true } }).attributes('role')).toBe('status')
  })

  it('DataToolbar renders search, filters and actions slots', () => {
    const w = mount(DataToolbar, { slots: { search: '<i class="s" />', filters: '<i class="f" />', actions: '<i class="a" />' } })
    for (const c of ['.s', '.f', '.a']) expect(w.find(c).exists()).toBe(true)
  })

  it('PageSection is a bordered card from the density tokens', () => {
    const css = source('ui/PageSection')
    expect(css).toContain('var(--radius-card)')
    expect(css).toContain('var(--card-padding)')
    expect(css).toMatch(/@media \(max-width: 768px\)[\s\S]*padding:\s*var\(--space-4\)/)
  })
})
