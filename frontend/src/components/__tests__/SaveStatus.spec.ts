import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import SaveStatus from '../SaveStatus.vue'
import { useEvaluationStore } from '@/stores/evaluation'

describe('SaveStatus buttons', () => {
  beforeEach(() => setActivePinia(createPinia()))

  function setup(status: string) {
    const store = useEvaluationStore()
    ;(store as unknown as { status: string }).status = status
    const spies = { retry: vi.spyOn(store, 'retry').mockResolvedValue(undefined as never), reload: vi.spyOn(store, 'reloadFromServer').mockResolvedValue(undefined as never), overwrite: vi.spyOn(store, 'overwrite').mockResolvedValue(undefined as never) }
    const w = mount(SaveStatus, { global: { plugins: [PrimeVue] } })
    return { w, spies }
  }
  const click = (w: ReturnType<typeof mount>, name: string) => w.findAll('button').find((b) => b.text() === name)!.trigger('click')

  it('Retry calls retry on failure', async () => {
    const { w, spies } = setup('failed')
    await click(w, 'Retry')
    expect(spies.retry).toHaveBeenCalledOnce()
  })

  it('Reload and Overwrite call the store on conflict', async () => {
    const { w, spies } = setup('conflict')
    await click(w, 'Reload')
    await click(w, 'Overwrite')
    expect(spies.reload).toHaveBeenCalledOnce()
    expect(spies.overwrite).toHaveBeenCalledOnce()
  })
})
