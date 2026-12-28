<script setup lang="ts">
import { useUndoToast } from '@/composables/useUndoToast'

const { toast, dismiss, pause, resume, runUndo } = useUndoToast()
</script>

<template>
  <div
    v-if="toast"
    class="undo-toast"
    :class="{ failed: toast.failed }"
    role="status"
    aria-live="off"
    data-testid="undo-toast"
    @mouseenter="pause"
    @mouseleave="resume"
    @focusin="pause"
    @focusout="resume"
    @keydown.esc="dismiss"
  >
    <span>{{ toast.message }}</span>
    <button v-if="toast.undo" type="button" data-testid="undo-toast-undo" @click="runUndo">Undo</button>
  </div>
</template>

<style scoped>
.undo-toast {
  position: fixed;
  left: var(--space-4);
  bottom: var(--space-4);
  z-index: 20;
  display: flex;
  align-items: center;
  gap: var(--space-4);
  max-width: calc(100vw - 2rem);
  padding: var(--space-2) var(--space-4);
  border-radius: var(--radius-card);
  background: var(--p-surface-800);
  color: var(--p-surface-0);
  box-shadow: var(--shadow-overlay);
}
.undo-toast.failed { background: var(--status-danger-text); }
.undo-toast button {
  min-width: 44px;
  min-height: max(44px, var(--control-height));
  padding: 0 var(--space-4);
  border: var(--border-width) solid var(--p-surface-0);
  border-radius: var(--radius);
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
}
.undo-toast button:focus-visible { outline-color: var(--p-surface-0); }
</style>
