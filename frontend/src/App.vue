<script setup lang="ts">
import { RouterView } from 'vue-router'

import AppShell from '@/components/AppShell.vue'
import { STEP_LABELS } from '@/steps'
import { useEvaluationStore } from '@/stores/evaluation'

const evaluation = useEvaluationStore()
</script>

<template>
  <AppShell>
    <template v-if="evaluation.name && $route.name === 'evaluation'" #evaluation-header>
      <strong>{{ evaluation.name }}</strong>
      <span v-if="evaluation.currentStep"> &middot; Step: {{ STEP_LABELS[evaluation.currentStep] }}</span>
    </template>
    <RouterView />
  </AppShell>
</template>
