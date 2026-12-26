import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

vi.mock('@/api/client', async (orig) => ({
  ...(await orig<typeof import('@/api/client')>()),
  getLeadNotifications: vi.fn<typeof import('@/api/client').getLeadNotifications>(),
}))
import { getLeadNotifications } from '@/api/client'
import AppShell from '../AppShell.vue'


const Stub = { template: '<p>view</p>' }

async function shell(path: string, slots = {}, unread = 0) {
  vi.mocked(getLeadNotifications).mockResolvedValue({ unread })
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
  const w = mount(AppShell, { global: { plugins: [router, createPinia()] }, slots })
  await flushPromises()
  return w
}

describe('AppShell', () => {
  it('renders live items as links and unavailable items as non-links', async () => {
    const wrapper = await shell('/')
    const live = wrapper.findAll('nav[aria-label="Primary"] a')
    expect(live.map((a) => a.text())).toEqual(['Home', 'Evaluate Property', 'My Properties', 'Compare', 'Settings'])
    for (const label of ['Portfolio', 'Market Research', 'Reports']) {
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

  it('hides the badge at 0 and keeps the plain link name', async () => {
    const w = await shell('/', {}, 0)
    expect(w.find('[data-testid="lead-badge"]').exists()).toBe(false)
    const link = w.findAll('nav[aria-label="Primary"] a').find((a) => a.text() === 'My Properties')!
    expect(link.attributes('aria-label')).toBeUndefined()
  })

  it('shows the count and includes it in the accessible name', async () => {
    const w = await shell('/', {}, 3)
    expect(w.get('[data-testid="lead-badge"]').text()).toBe('3')
    const link = w.get('[data-testid="lead-badge"]').element.closest('a')!
    expect(link.getAttribute('aria-label')).toBe('My Properties, 3 new leads')
    expect(w.findAll('[data-testid="lead-badge"]')).toHaveLength(1) // Compare has none
  })

  it('uses the singular and caps at 99+', async () => {
    const one = await shell('/', {}, 1)
    expect(one.get('a[aria-label]').attributes('aria-label')).toBe('My Properties, 1 new lead')
    const many = await shell('/', {}, 150)
    expect(many.get('[data-testid="lead-badge"]').text()).toBe('99+')
    expect(many.get('a[aria-label]').attributes('aria-label')).toBe('My Properties, 150 new leads')
  })

  it('announces an increase in a polite live region', async () => {
    vi.useFakeTimers()
    try {
      const w = await shell('/', {}, 1)
      const region = w.get('[data-testid="lead-announcement"]')
      expect(region.attributes('aria-live')).toBe('polite')
      expect(region.text()).toBe('')
      vi.mocked(getLeadNotifications).mockResolvedValue({ unread: 2 })
      await vi.advanceTimersByTimeAsync(60_000)
      expect(region.text()).toBe('1 new lead')
    } finally {
      vi.useRealTimers()
    }
  })
})
