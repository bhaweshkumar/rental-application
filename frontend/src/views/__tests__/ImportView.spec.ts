import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import ImportView from '../ImportView.vue'

describe('ImportView (REQ-806)', () => {
  it('hosts the CRM import and offers a way back to Deals only after an import', async () => {
    const Stub = { template: '<p />' }
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/app/deals', name: 'deals', component: Stub }, { path: '/app/deals/import', component: Stub }] })
    await router.push('/app/deals/import')
    const w = mount(ImportView, { global: { plugins: [router, PrimeVue] } })
    expect(w.get('h1').text()).toBe('Import deals')
    expect(w.find('[data-testid="crm-import"]').exists()).toBe(true)
    expect(w.text()).not.toContain('Back to Deals')
    w.findComponent({ name: 'CrmImport' }).vm.$emit('imported')
    await w.vm.$nextTick()
    expect(w.get('a').attributes('href')).toBe('/app/deals')
  })
})
