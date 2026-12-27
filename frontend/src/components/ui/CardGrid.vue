<template>
  <div class="card-grid"><slot /></div>
</template>

<style scoped>
.card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--card-min, 14rem)), 1fr));
  gap: var(--space-4);
}
</style>
