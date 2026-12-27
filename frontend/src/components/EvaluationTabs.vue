<script setup lang="ts">
import { EVALUATION_TABS } from '@/evaluationTabs'

defineProps<{ current: string; id: string }>()
</script>

<template>
  <nav aria-label="Evaluation sections" class="tabs">
    <ul>
      <li v-for="tab in EVALUATION_TABS" :key="tab.key">
        <router-link :to="{ name: tab.routeName, params: { id, ...tab.params } }" :aria-current="current === tab.key ? 'page' : undefined">{{ tab.label }}</router-link>
      </li>
    </ul>
  </nav>
</template>

<style scoped>
.tabs ul { display: flex; flex-wrap: wrap; gap: 0.25rem 1rem; list-style: none; padding: 0; margin: 0 0 1rem; border-bottom: 1px solid #cbd5e1; }
.tabs a { display: inline-block; padding: 0.5rem 0.25rem; color: inherit; }
.tabs a[aria-current='page'] { font-weight: 700; border-bottom: 3px solid var(--p-primary-color, #0f766e); }
</style>
