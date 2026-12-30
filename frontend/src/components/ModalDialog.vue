<script setup lang="ts">
import { nextTick, ref, toRef, watch } from 'vue'

import { useFocusReturn } from '@/composables/useFocusReturn'

const props = defineProps<{ open: boolean; title: string; dismissOnBackdrop?: boolean }>()
const emit = defineEmits<{ close: [] }>()
const panel = ref<HTMLElement | null>(null)
const titleId = `dlg-${Math.random().toString(36).slice(2)}`
useFocusReturn(toRef(props, 'open'))

const FOCUSABLE = 'button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), a[href], [tabindex]:not([tabindex="-1"])'
watch(() => props.open, async (o) => {
  if (!o) return
  await nextTick()
  ;(panel.value?.querySelector<HTMLElement>(FOCUSABLE) ?? panel.value)?.focus()
})

function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape') {
    e.stopPropagation()
    emit('close')
    return
  }
  if (e.key !== 'Tab' || !panel.value) return
  const items = [...panel.value.querySelectorAll<HTMLElement>(FOCUSABLE)]
  if (!items.length) return e.preventDefault()
  const first = items[0]!
  const last = items[items.length - 1]!
  if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus() }
  else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus() }
}
</script>

<template>
  <div v-if="open" class="backdrop" @click.self="dismissOnBackdrop && emit('close')">
    <div ref="panel" role="dialog" aria-modal="true" :aria-labelledby="titleId" tabindex="-1" class="panel" @keydown="onKey">
      <h2 :id="titleId">{{ title }}</h2>
      <slot />
    </div>
  </div>
</template>

<style scoped>
.backdrop { position: fixed; inset: 0; background: var(--overlay-backdrop); display: flex; align-items: center; justify-content: center; z-index: 50; padding: var(--space-3); }
.panel h2 { margin: 0 0 var(--space-4); font-size: var(--text-xl); }
.panel { background: var(--color-surface); color: var(--color-text); border-radius: var(--radius-card); padding: var(--card-padding); box-shadow: var(--shadow-overlay); max-width: 32rem; width: 100%; max-height: 90vh; overflow: auto; }
</style>
