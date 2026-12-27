<script setup lang="ts">
import { useRoute } from 'vue-router'

const route = useRoute()
</script>

<template>
  <h1>{{ route.meta.title }}</h1>
  <p data-testid="module-placeholder">Coming soon. This module is not built yet.</p>
</template>

<style scoped>
[data-testid="module-placeholder"] { color: var(--color-text-muted); }
</style>
