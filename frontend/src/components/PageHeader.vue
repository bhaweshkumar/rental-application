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
  gap: 0.5rem 0.75rem;
  margin: 0 0 1rem;
  padding-bottom: 0.75rem;
  border-bottom: 1px solid var(--p-surface-200);
}
.page-title {
  margin: 0;
  font-size: 1.125rem;
  font-weight: 600;
}
.chips {
  display: inline-flex;
  gap: 0.5rem;
}
.actions {
  margin-left: auto;
}
</style>
