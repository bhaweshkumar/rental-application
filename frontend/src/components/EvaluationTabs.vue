<script setup lang="ts">
import { EVALUATION_TABS, type EvaluationTab } from '@/evaluationTabs'

const props = defineProps<{ current: string; id: string; strategy?: string }>()
// A tab with a strategies filter hides for a known strategy outside it; an unknown strategy (view without the detail) keeps it.
const visible = (tab: EvaluationTab) => !tab.strategies || !props.strategy || tab.strategies.includes(props.strategy)
</script>

<template>
  <nav aria-label="Evaluation sections" class="tabs">
    <ul>
      <li v-for="tab in EVALUATION_TABS.filter(visible)" :key="tab.key">
        <router-link :to="{ name: tab.routeName, params: { id, ...tab.params } }" :aria-current="current === tab.key ? 'page' : undefined">{{ tab.label }}</router-link>
      </li>
    </ul>
  </nav>
</template>

<style scoped>
.tabs ul { display: flex; flex-wrap: wrap; gap: var(--space-1) var(--space-5); list-style: none; padding: 0; margin: 0 0 var(--space-5); border-bottom: var(--border); }
.tabs a { display: inline-flex; align-items: center; min-height: var(--control-height); padding: 0 var(--space-1); color: var(--color-text-muted); font-size: var(--text-sm); font-weight: 500; text-decoration: none; border-bottom: 3px solid transparent; }
.tabs a:hover { color: var(--color-text); }
.tabs a[aria-current='page'] { color: var(--p-primary-color); font-weight: 600; border-bottom-color: var(--p-primary-color); }
</style>
