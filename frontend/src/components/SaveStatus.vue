<script setup lang="ts">
import { useEvaluationStore } from '@/stores/evaluation'

const evaluation = useEvaluationStore()
</script>

<template>
  <div role="status" aria-live="polite" class="save-status">
    <span>{{ evaluation.statusText }}</span>
    <button v-if="evaluation.status === 'failed'" type="button" @click="evaluation.retry()">Retry</button>
    <template v-if="evaluation.status === 'conflict'">
      <button type="button" @click="evaluation.reloadFromServer()">Reload</button>
      <button type="button" @click="evaluation.overwrite()">Overwrite</button>
    </template>
  </div>
</template>
