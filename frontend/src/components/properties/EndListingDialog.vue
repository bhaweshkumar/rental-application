<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'

import type { ListingEndReason } from '@/api/client'
import ModalDialog from '@/components/ModalDialog.vue'

const props = defineProps<{ open: boolean; busy?: boolean }>()
const emit = defineEmits<{ confirm: [ListingEndReason]; close: [] }>()

const reason = ref<ListingEndReason>('withdrawn')
watch(() => props.open, (o) => {
  if (o) reason.value = 'withdrawn'
})
</script>

<template>
  <ModalDialog :open="open" title="End this listing" @close="emit('close')">
    <label for="end-reason">Why is it ending?</label>
    <select id="end-reason" v-model="reason" class="ui-select" data-testid="end-reason">
      <option value="rented">Rented</option>
      <option value="withdrawn">Withdrawn</option>
      <option value="expired">Expired</option>
    </select>
    <p v-if="reason === 'rented'" class="note" data-testid="end-note">The unit will be marked leased. You can change it to vacant later.</p>
    <div class="actions">
      <Button label="End listing" data-testid="end-confirm" :loading="busy" @click="emit('confirm', reason)" />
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
