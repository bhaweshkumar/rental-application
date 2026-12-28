<script setup lang="ts">
import { computed } from 'vue'
import { RouterView, useRoute } from 'vue-router'

import AppShell from '@/components/AppShell.vue'
import ChangeStrategy from '@/components/ChangeStrategy.vue'
import PageHeader from '@/components/PageHeader.vue'
import { dealLabel, useDealLabelFetch } from '@/composables/useDealLabel'
import { STRATEGY_LABELS } from '@/steps'
import { useEvaluationStore } from '@/stores/evaluation'

const DEAL_ROUTES = ['deal-step', 'deal-history', 'deal-snapshot', 'deal-activity']
// Sensitivity and Comps need the deal name for the crumb but show no PageHeader.
const LABEL_ROUTES = [...DEAL_ROUTES, 'deal-sensitivity', 'deal-scenarios', 'deal-comps', 'deal-actuals', 'deal-attachments', 'deal-inspection']
const route = useRoute()
const evaluation = useEvaluationStore()
const showHeader = computed(() => DEAL_ROUTES.includes(String(route.name)))
// The store may still hold the previous deal while the next one loads.
const routeId = computed(() => (LABEL_ROUTES.includes(String(route.name)) ? String(route.params.id) : null))
useDealLabelFetch(routeId)
const label = computed(() => (routeId.value ? dealLabel(routeId.value, evaluation) : null))
</script>

<template>
  <AppShell>
    <template v-if="showHeader" #page-header>
      <PageHeader :title="label?.name ?? 'Deal'">
        <template v-if="label" #chips>
          <span class="chip" data-testid="header-strategy">{{ STRATEGY_LABELS[label.strategy] ?? label.strategy }}</span>
        </template>
        <template v-if="evaluation.id === routeId" #actions><ChangeStrategy /></template>
      </PageHeader>
    </template>
    <RouterView />
  </AppShell>
</template>

<style scoped>
.chip {
  padding: var(--space-1) var(--space-2);
  border-radius: var(--radius-pill);
  background: var(--p-primary-50);
  color: var(--p-primary-color);
  font-size: var(--text-sm);
}
</style>
