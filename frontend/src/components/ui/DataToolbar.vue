<template>
  <div class="data-toolbar">
    <div v-if="$slots.search" class="toolbar-search"><slot name="search" /></div>
    <div v-if="$slots.filters" class="toolbar-filters"><slot name="filters" /></div>
    <div v-if="$slots.actions" class="toolbar-actions"><slot name="actions" /></div>
  </div>
</template>

<style scoped>
.data-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
  margin-bottom: var(--space-4);
}
.toolbar-search {
  flex: 1 1 16rem;
  max-width: 24rem;
}
.toolbar-filters {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
.toolbar-actions {
  margin-left: auto;
  display: flex;
  gap: var(--space-2);
}
</style>
