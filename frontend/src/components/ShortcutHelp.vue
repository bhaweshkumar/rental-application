<script setup lang="ts">
import ModalDialog from '@/components/ModalDialog.vue'
import { helpOpen, NAV_COMMANDS } from '@/composables/useShortcuts'

const close = () => (helpOpen.value = false)
</script>

<template>
  <ModalDialog :open="helpOpen" title="Keyboard shortcuts" data-testid="shortcut-help" dismiss-on-backdrop @close="close">
    <div>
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
      <button type="button" @click="close">Close</button>
    </div>
  </ModalDialog>
</template>

<style scoped>
dl { display: grid; grid-template-columns: 1fr auto; gap: var(--space-1) var(--space-4); font-size: var(--text-sm); }
dd { margin: 0; }
kbd { padding: 0 var(--space-1); border: var(--border-width) solid var(--p-surface-500); border-radius: var(--radius); font-family: inherit; }
button { min-width: 44px; min-height: 44px; padding: 0 var(--space-4); font: inherit; }
</style>
