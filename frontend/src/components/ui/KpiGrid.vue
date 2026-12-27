<script setup lang="ts">
// as="ul" gives list semantics: children must be li elements.
withDefaults(defineProps<{ as?: 'div' | 'ul' | 'dl' }>(), { as: 'div' })
</script>

<template>
  <component :is="as" class="kpi-grid"><slot /></component>
</template>

<style scoped>
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 10rem), 1fr));
  gap: var(--space-3);
  list-style: none;
  margin: 0;
  padding: 0;
}
.kpi-grid > * {
  min-width: 0;
}
</style>
