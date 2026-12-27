<script setup lang="ts">
import { nextTick, onMounted, ref, useTemplateRef } from 'vue'
import { useRouter } from 'vue-router'

import { listStrategies, type StrategyInfo } from '@/api/client'
import { useFocusReturn } from '@/composables/useFocusReturn'
import { stepsFor } from '@/steps'
import { useEvaluationStore } from '@/stores/evaluation'

const store = useEvaluationStore()
const router = useRouter()
const open = ref(false)
const strategies = ref<StrategyInfo[]>([])
const choice = ref('')
const busy = ref(false)
const message = ref('')
const panel = useTemplateRef<HTMLElement>('panel')
useFocusReturn(open)

onMounted(async () => {
  try {
    strategies.value = (await listStrategies()).filter((s) => s.enabled)
  } catch {
    strategies.value = [] // the action stays disabled; the evaluation itself is unaffected
  }
})

async function show() {
  choice.value = store.strategy
  message.value = ''
  open.value = true
  await nextTick()
  panel.value?.querySelector<HTMLElement>('input[type=radio]:checked, input[type=radio]')?.focus()
}
const close = () => (open.value = false)

// Keep Tab inside the dialog while it is modal.
function trap(e: KeyboardEvent) {
  const items = [...(panel.value?.querySelectorAll<HTMLElement>('input, button:not([disabled])') ?? [])]
  if (!items.length) return
  const first = items[0]!
  const last = items[items.length - 1]!
  const wrap = e.shiftKey ? document.activeElement === first : document.activeElement === last
  if (!wrap) return
  e.preventDefault()
  ;(e.shiftKey ? last : first).focus()
}

async function confirm() {
  if (busy.value) return
  if (choice.value === store.strategy) return close()
  busy.value = true
  const target = choice.value
  const ok = await store.changeStrategy(target)
  busy.value = false
  if (!ok) {
    message.value = store.status === 'conflict' ? store.statusText : (store.error?.message ?? 'Could not change the strategy.')
    return
  }
  close()
  const label = strategies.value.find((s) => s.name === target)?.label ?? target
  message.value = `Strategy changed to ${label}.`
  await router.replace({ name: 'deal-step', params: { id: store.id!, step: stepsFor(target)[0]! } })
}
</script>

<template>
  <button type="button" data-testid="change-strategy" :disabled="store.archived || !strategies.length" @click="show">Change strategy</button>
  <p class="sr-only" role="status" aria-live="polite" data-testid="change-strategy-status">{{ open ? '' : message }}</p>
  <div v-if="open" class="backdrop" @click.self="close">
    <div
      ref="panel"
      role="dialog"
      aria-modal="true"
      aria-labelledby="change-strategy-h"
      class="panel"
      data-testid="change-strategy-dialog"
      @keydown.esc.stop="close"
      @keydown.tab="trap"
    >
      <h2 id="change-strategy-h">Change strategy</h2>
      <p>All inputs are kept. Saved analyses and decisions become outdated.</p>
      <fieldset>
        <legend>Strategy</legend>
        <label v-for="s in strategies" :key="s.name" class="radio">
          <input v-model="choice" type="radio" name="change-strategy" :value="s.name" />
          {{ s.label }}
        </label>
      </fieldset>
      <p v-if="message" role="alert" data-testid="change-strategy-error">{{ message }}</p>
      <div class="buttons">
        <button type="button" data-testid="change-strategy-confirm" :disabled="busy" @click="confirm">Change strategy</button>
        <button type="button" @click="close">Cancel</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.backdrop { position: fixed; inset: 0; z-index: 30; display: grid; place-items: center; background: rgb(15 23 42 / 0.5); }
.panel { width: min(28rem, calc(100vw - 2rem)); padding: 1rem 1.5rem; border-radius: 8px; background: #fff; color: #1e293b; }
fieldset { border: 0; padding: 0; margin: 0 0 1rem; }
legend { font-weight: 600; }
.radio { display: block; margin: 0.25rem 0; }
.buttons { display: flex; gap: 0.5rem; }
button { min-width: 44px; min-height: 44px; padding: 0 1rem; font: inherit; }
button:focus-visible, input:focus-visible { outline: 3px solid var(--p-primary-color, #0f766e); outline-offset: 2px; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
