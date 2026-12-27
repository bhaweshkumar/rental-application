<script setup lang="ts">
import { useUndoToast } from '@/composables/useUndoToast'

const { toast, dismiss, pause, resume, runUndo } = useUndoToast()
</script>

<template>
  <div
    v-if="toast"
    :key="toast.seq"
    class="undo-toast"
    :class="{ failed: toast.failed }"
    role="status"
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
  left: 1rem;
  bottom: 1rem;
  z-index: 20;
  display: flex;
  align-items: center;
  gap: 1rem;
  max-width: calc(100vw - 2rem);
  padding: 0.5rem 1rem;
  border-radius: 8px;
  background: #1e293b;
  color: #fff;
}
.undo-toast.failed { background: #7f1d1d; }
.undo-toast button {
  min-width: 44px;
  min-height: 44px;
  padding: 0 1rem;
  border: 1px solid #fff;
  border-radius: 6px;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
}
.undo-toast button:focus-visible { outline: 3px solid #fde047; outline-offset: 2px; }
</style>
