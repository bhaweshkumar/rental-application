<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'

import type { LeaseEndReason } from '@/api/client'
import ModalDialog from '@/components/ModalDialog.vue'

const props = defineProps<{ open: boolean; busy?: boolean }>()
const emit = defineEmits<{ confirm: [LeaseEndReason]; close: [] }>()

const reason = ref<LeaseEndReason>('completed')
watch(() => props.open, (o) => {
  if (o) reason.value = 'completed'
})
</script>

<template>
  <ModalDialog :open="open" title="End this lease" @close="emit('close')">
    <label for="end-lease-reason">Why is it ending?</label>
    <select id="end-lease-reason" v-model="reason" class="ui-select" data-testid="end-lease-reason">
      <option value="completed">Completed</option>
      <option value="terminated">Terminated early</option>
    </select>
    <p class="note">The unit will be marked vacant.</p>
    <div class="actions">
      <Button label="End lease" data-testid="end-lease-confirm" :loading="busy" @click="emit('confirm', reason)" />
      <Button label="Cancel" severity="secondary" @click="emit('close')" />
    </div>
  </ModalDialog>
</template>

<style scoped>
label {
  display: block;
  margin-bottom: var(--space-1);
  font-size: var(--text-sm);
  font-weight: 500;
}
.note {
  color: var(--color-text-muted);
  font-size: var(--text-sm);
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-top: var(--space-4);
}
</style>
