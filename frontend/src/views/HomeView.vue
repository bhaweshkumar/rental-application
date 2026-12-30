<script setup lang="ts">
import { onMounted } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'

import LocalMetricsPanel from '@/components/LocalMetricsPanel.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import KpiGrid from '@/components/ui/KpiGrid.vue'
import { useEvaluationsStore } from '@/stores/evaluations'

const store = useEvaluationsStore()
onMounted(() => store.load())
const stepPath = (id: string, step: string) => `/app/deals/${encodeURIComponent(id)}/${step}`
</script>

<template>
  <h1>Home</h1>
  <p class="actions">
    <RouterLink to="/app/deals/new" custom v-slot="{ navigate, href }">
      <Button as="a" :href="href" label="Evaluate a property" @click="navigate" />
    </RouterLink>
    <RouterLink to="/app/deals" custom v-slot="{ navigate, href }">
      <Button as="a" :href="href" label="Deals" severity="secondary" @click="navigate" />
    </RouterLink>
  </p>

  <Message v-if="store.error" severity="error" role="alert">
    Could not load your evaluations: {{ store.error }}
    <Button label="Retry" size="small" :loading="store.loading" @click="store.load()" />
  </Message>

  <p v-else-if="!store.loaded" role="status">Loading...</p>

  <template v-else>
    <p v-if="store.resumable">
      <RouterLink :to="stepPath(store.resumable.id, store.resumable.current_step)">Resume evaluation</RouterLink>
      ({{ store.resumable.name }})
    </p>

    <KpiGrid as="dl" aria-label="Evaluation counts" class="counts">
      <div><dt>Total evaluations</dt><dd class="num" data-testid="count-total">{{ store.counts.total }}</dd></div>
      <div><dt>In progress</dt><dd class="num" data-testid="count-incomplete">{{ store.counts.incomplete }}</dd></div>
      <div><dt>Complete</dt><dd class="num" data-testid="count-complete">{{ store.complete }}</dd></div>
    </KpiGrid>

    <EmptyState v-if="store.counts.total === 0" status title="No evaluations yet" description="Start by evaluating a property." />
    <section v-else aria-labelledby="recent-h">
      <h2 id="recent-h">Recent evaluations</h2>
      <ul class="dense-list">
        <li v-for="item in store.items.slice(0, 5)" :key="item.id">
          <RouterLink :to="stepPath(item.id, item.current_step)">{{ item.name }}</RouterLink>
          <span v-if="item.address"> - {{ item.address }}</span>
          - {{ item.complete ? 'Complete' : 'In progress' }}
        </li>
      </ul>
    </section>
  </template>

  <div class="table-wrap" tabindex="0" role="region" aria-label="Local metrics scroll area"><LocalMetricsPanel /></div>
</template>

<style scoped>
.table-wrap { position: relative; max-width: 100%; overflow-x: auto; } /* the metrics table scrolls here, not the page */
.actions { display: flex; flex-wrap: wrap; gap: var(--space-2); }
.counts { margin: 0 0 var(--space-4); }
.counts > div { padding: var(--space-4) var(--card-padding); border: var(--border); border-radius: var(--radius-card); background: var(--color-surface); }
.counts dt { font-size: var(--text-sm); font-weight: 600; color: var(--color-text-muted); }
.counts dd { margin: 0 0 var(--space-2); font-size: var(--text-xl); font-weight: 700; }
</style>
