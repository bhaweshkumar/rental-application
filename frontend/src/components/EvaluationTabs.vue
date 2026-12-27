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
.tabs ul { display: flex; flex-wrap: wrap; gap: var(--space-1) var(--space-4); list-style: none; padding: 0; margin: 0 0 var(--space-4); border-bottom: var(--border); }
.tabs a { display: inline-block; padding: var(--space-2) var(--space-1); color: inherit; font-size: var(--text-sm); }
.tabs a[aria-current='page'] { font-weight: 700; border-bottom: 3px solid var(--p-primary-color); }
</style>
