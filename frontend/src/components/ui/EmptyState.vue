<script setup lang="ts">
// status: announce as a live region; only for states that appear after a load, not fixed page content.
defineProps<{ title: string; description?: string; status?: boolean }>()
</script>

<template>
  <div class="empty-state" :role="status ? 'status' : undefined">
    <p class="empty-title">{{ title }}</p>
    <p v-if="description" class="empty-description">{{ description }}</p>
    <div v-if="$slots.action" class="empty-action"><slot name="action" /></div>
  </div>
</template>

<style scoped>
.empty-state {
  display: grid;
  justify-items: center;
  gap: var(--space-2);
  padding: var(--space-7) var(--space-5);
  text-align: center;
  border: 1px dashed var(--p-surface-300);
  border-radius: var(--radius-card);
  background: var(--color-surface);
}
.empty-title {
  margin: 0;
  font-size: var(--text-lg);
  font-weight: 600;
}
.empty-description {
  margin: 0;
  max-width: 32rem;
  color: var(--color-text-muted);
}
.empty-action {
  margin-top: var(--space-2);
}
</style>
