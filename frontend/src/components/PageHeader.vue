<script setup lang="ts">
defineProps<{ title: string }>()
</script>

<template>
  <div class="page-header">
    <!-- Not a heading: each view owns its h1, which receives focus on navigation. -->
    <p class="page-title" data-testid="page-title">{{ title }}</p>
    <span class="chips"><slot name="chips" /></span>
    <span v-if="$slots.actions" class="actions"><slot name="actions" /></span>
  </div>
</template>

<style scoped>
.page-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2) var(--space-3);
  margin: 0 0 var(--space-4);
  padding-bottom: var(--space-3);
  border-bottom: var(--border);
}
.page-title {
  margin: 0;
  font-size: var(--text-lg);
  font-weight: 600;
}
.chips {
  display: inline-flex;
  gap: var(--space-2);
}
.actions {
  margin-left: auto;
}
</style>
