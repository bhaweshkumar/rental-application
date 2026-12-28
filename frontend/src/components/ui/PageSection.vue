<script setup lang="ts">
defineProps<{ title: string; id?: string }>()
</script>

<template>
  <section class="page-section" :aria-labelledby="id ? `${id}-h` : undefined">
    <h2 :id="id ? `${id}-h` : undefined" class="page-section-title">{{ title }}</h2>
    <slot />
  </section>
</template>

<style scoped>
.page-section {
  margin: 0 0 var(--space-5);
  padding: var(--card-padding);
  background: var(--color-surface);
  border: var(--border);
  border-radius: var(--radius-card);
}
.page-section-title {
  margin: 0 0 var(--space-4);
  font-size: var(--text-lg);
}
@media (max-width: 768px) {
  .page-section {
    padding: var(--space-4);
  }
}
</style>
