import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

import AppShell from '../AppShell.vue'

const Stub = { template: '<p>view</p>' }

async function shell(path: string, slots = {}) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: Stub, meta: { section: 'home', title: 'Home' } },
      { path: '/evaluate/new', component: Stub, meta: { section: 'evaluate', title: 'Evaluate Property' } },
      { path: '/properties', component: Stub, meta: { section: 'properties', title: 'My Properties' } },
      { path: '/compare', name: 'compare', component: Stub, meta: { section: 'properties', title: 'Compare' } },
      { path: '/evaluations/:id/:step', name: 'evaluation', component: Stub, meta: { section: 'properties' } },
    ],
  })
  await router.push(path)
  await router.isReady()
  return mount(AppShell, { global: { plugins: [router] }, slots })
}

describe('AppShell', () => {
  it('renders live items as links and unavailable items as non-links', async () => {
    const wrapper = await shell('/')
    const live = wrapper.findAll('nav[aria-label="Primary"] a')
    expect(live.map((a) => a.text())).toEqual(['Home', 'Evaluate Property', 'My Properties', 'Compare'])
    for (const label of ['Portfolio', 'Market Research', 'Reports', 'Settings']) {
      const item = wrapper.findAll('[aria-disabled="true"]').find((el) => el.text().startsWith(label))!
      expect(item.element.tagName).not.toBe('A')
      expect(item.attributes('href')).toBeUndefined()
      expect(item.attributes('tabindex')).toBeUndefined()
      expect(item.text()).toContain('Not yet available')
    }
  })

  it('marks only the active section with aria-current', async () => {
    const wrapper = await shell('/evaluate/new')
    const current = wrapper.findAll('nav[aria-label="Primary"] [aria-current="page"]')
    expect(current.map((el) => el.text())).toEqual(['Evaluate Property'])
  })

  it('keeps My Properties active on an evaluation route and shows breadcrumbs', async () => {
    const wrapper = await shell('/evaluations/abc/income')
    expect(wrapper.find('nav[aria-label="Primary"] [aria-current="page"]').text()).toBe('My Properties')
    expect(wrapper.find('nav[aria-label="Breadcrumb"]').text()).toContain('Evaluation: Income')
  })

  it('shows the evaluation header only when provided', async () => {
    expect((await shell('/')).find('.evaluation-header').exists()).toBe(false)
    const wrapper = await shell('/evaluations/abc/income', { 'evaluation-header': 'Maple St duplex' })
    expect(wrapper.find('.evaluation-header').text()).toBe('Maple St duplex')
  })

  it('has landmarks, skip link and a menu toggle', async () => {
    const wrapper = await shell('/')
    expect(wrapper.find('header').exists()).toBe(true)
    expect(wrapper.find('main#main').exists()).toBe(true)
    expect(wrapper.find('a.skip-link').attributes('href')).toBe('#main')
    const button = wrapper.find('button.menu-button')
    expect(button.attributes('aria-expanded')).toBe('false')
    await button.trigger('click')
    expect(button.attributes('aria-expanded')).toBe('true')
  })
})
