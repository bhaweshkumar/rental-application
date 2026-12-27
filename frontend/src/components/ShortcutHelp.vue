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
      </dl>
      <p>Single-key shortcuts can be turned off in Settings. Cmd or Ctrl+K always works.</p>
      <button ref="closeButton" type="button" @click="close">Close</button>
    </div>
  </div>
</template>

<style scoped>
.backdrop { position: fixed; inset: 0; z-index: 30; display: grid; place-items: center; background: rgb(15 23 42 / 0.5); }
.panel { width: min(28rem, calc(100vw - 2rem)); padding: 1rem 1.5rem; border-radius: 8px; background: #fff; color: #1e293b; }
dl { display: grid; grid-template-columns: 1fr auto; gap: 0.25rem 1rem; }
dd { margin: 0; }
kbd { padding: 0 0.35rem; border: 1px solid #64748b; border-radius: 4px; font-family: inherit; }
button { min-width: 44px; min-height: 44px; padding: 0 1rem; font: inherit; }
button:focus-visible { outline: 3px solid var(--p-primary-color, #0f766e); outline-offset: 2px; }
</style>
