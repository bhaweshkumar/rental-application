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
}
.page-section-title {
  margin: 0 0 var(--space-3);
  padding-bottom: var(--space-2);
  border-bottom: var(--border);
  font-size: var(--text-lg);
}
</style>
