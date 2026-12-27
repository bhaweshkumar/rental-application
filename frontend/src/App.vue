<script setup lang="ts">
import { computed } from 'vue'
import { RouterView, useRoute } from 'vue-router'

import AppShell from '@/components/AppShell.vue'
import PageHeader from '@/components/PageHeader.vue'
import { STRATEGY_LABELS } from '@/steps'
import { useEvaluationStore } from '@/stores/evaluation'

const DEAL_ROUTES = ['deal-step', 'deal-history', 'deal-snapshot', 'deal-activity']
const route = useRoute()
const evaluation = useEvaluationStore()
const showHeader = computed(() => DEAL_ROUTES.includes(String(route.name)))
// The store may still hold the previous deal while the next one loads.
const loaded = computed(() => evaluation.id === String(route.params.id) && !!evaluation.name)
</script>

<template>
  <AppShell>
    <template v-if="showHeader" #page-header>
      <PageHeader :title="loaded ? evaluation.name! : 'Deal'">
        <template v-if="loaded" #chips>
          <span class="chip" data-testid="header-strategy">{{ STRATEGY_LABELS[evaluation.strategy] ?? evaluation.strategy }}</span>
        </template>
      </PageHeader>
    </template>
    <RouterView />
  </AppShell>
</template>

<style scoped>
.chip {
  padding: 0.125rem 0.625rem;
  border-radius: 999px;
  background: var(--p-primary-50);
  color: var(--p-primary-color);
  font-size: 0.8125rem;
}
</style>
