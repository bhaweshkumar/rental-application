<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'

import { useFocusReturn } from '@/composables/useFocusReturn'
import { helpOpen, NAV_COMMANDS } from '@/composables/useShortcuts'

const closeButton = ref<HTMLButtonElement | null>(null)
useFocusReturn(helpOpen)
watch(helpOpen, async (o) => {
  if (!o) return
  await nextTick()
  closeButton.value?.focus()
})
const close = () => (helpOpen.value = false)
</script>

<template>
  <div v-if="helpOpen" class="backdrop" @click.self="close">
    <div role="dialog" aria-modal="true" aria-labelledby="shortcut-help-h" class="panel" data-testid="shortcut-help" @keydown.esc.stop="close" @keydown.tab.prevent>
      <h2 id="shortcut-help-h">Keyboard shortcuts</h2>
      <dl>
        <template v-for="c in NAV_COMMANDS" :key="c.to">
          <dt>{{ c.label }}</dt>
          <dd><kbd>{{ c.keys }}</kbd></dd>
        </template>
        <dt>This help</dt>
        <dd><kbd>?</kbd></dd>
        <dt>Command palette</dt>
        <dd><kbd>Cmd+K</kbd> or <kbd>Ctrl+K</kbd></dd>
        <dt>Toggle sidebar</dt>
        <dd><kbd>Cmd+B</kbd> or <kbd>Ctrl+B</kbd></dd>
      </dl>
      <p>Single-key shortcuts can be turned off in Settings. Cmd or Ctrl+K and Cmd or Ctrl+B always work.</p>
      <button ref="closeButton" type="button" @click="close">Close</button>
    </div>
  </div>
</template>

<style scoped>
.backdrop { position: fixed; inset: 0; z-index: 30; display: grid; place-items: center; background: var(--overlay-backdrop); }
.panel { width: min(28rem, calc(100vw - 2rem)); padding: var(--space-4) var(--space-5); border-radius: var(--radius); background: var(--color-surface); color: var(--color-text); box-shadow: var(--shadow-overlay); }
dl { display: grid; grid-template-columns: 1fr auto; gap: var(--space-1) var(--space-4); font-size: var(--text-sm); }
dd { margin: 0; }
kbd { padding: 0 var(--space-1); border: var(--border-width) solid var(--p-surface-500); border-radius: var(--radius); font-family: inherit; }
button { min-width: 44px; min-height: 44px; padding: 0 var(--space-4); font: inherit; }
</style>
