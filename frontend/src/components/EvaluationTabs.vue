<script setup lang="ts">
defineProps<{ current: 'steps' | 'history' | 'activity'; id: string }>()
</script>

<template>
  <nav aria-label="Evaluation sections" class="tabs">
    <ul>
      <li>
        <router-link :to="{ name: 'evaluation', params: { id, step: 'property' } }" :aria-current="current === 'steps' ? 'page' : undefined">Steps</router-link>
      </li>
      <li>
        <router-link :to="{ name: 'evaluation-history', params: { id } }" :aria-current="current === 'history' ? 'page' : undefined">History</router-link>
      </li>
      <li>
        <router-link :to="{ name: 'evaluation-activity', params: { id } }" :aria-current="current === 'activity' ? 'page' : undefined">Activity</router-link>
      </li>
    </ul>
  </nav>
</template>

<style scoped>
.tabs ul { display: flex; gap: 1rem; list-style: none; padding: 0; margin: 0 0 1rem; border-bottom: 1px solid #cbd5e1; }
.tabs a { display: inline-block; padding: 0.5rem 0.25rem; color: inherit; }
.tabs a[aria-current='page'] { font-weight: 700; border-bottom: 3px solid var(--p-primary-color, #0f766e); }
</style>
