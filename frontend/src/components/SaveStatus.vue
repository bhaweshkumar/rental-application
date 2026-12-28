<script setup lang="ts">
import Button from 'primevue/button'
import { useEvaluationStore } from '@/stores/evaluation'

const evaluation = useEvaluationStore()
</script>

<template>
  <div role="status" aria-live="polite" class="save-status">
    <span>{{ evaluation.statusText }}</span>
    <Button v-if="evaluation.status === 'failed'" type="button" @click="evaluation.retry()" severity="secondary" label="Retry"/>
    <template v-if="evaluation.status === 'conflict'">
      <Button type="button" @click="evaluation.reloadFromServer()" severity="secondary" label="Reload"/>
      <Button type="button" @click="evaluation.overwrite()" severity="danger" label="Overwrite"/>
    </template>
  </div>
</template>
