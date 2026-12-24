<script setup lang="ts">
import { onMounted } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'

import LocalMetricsPanel from '@/components/LocalMetricsPanel.vue'
import { useEvaluationsStore } from '@/stores/evaluations'

const store = useEvaluationsStore()
onMounted(() => store.load())
const stepPath = (id: string, step: string) => `/evaluations/${id}/${step}`
</script>

<template>
  <h1>Home</h1>
  <p>
    <RouterLink to="/evaluate/new" custom v-slot="{ navigate, href }">
      <Button as="a" :href="href" label="Evaluate a property" @click="navigate" />
    </RouterLink>
    <RouterLink to="/properties" custom v-slot="{ navigate, href }">
      <Button as="a" :href="href" label="My Properties" severity="secondary" @click="navigate" />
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

    <dl aria-label="Evaluation counts">
      <dt>Total evaluations</dt>
      <dd data-testid="count-total">{{ store.counts.total }}</dd>
      <dt>In progress</dt>
      <dd data-testid="count-incomplete">{{ store.counts.incomplete }}</dd>
      <dt>Complete</dt>
      <dd data-testid="count-complete">{{ store.complete }}</dd>
    </dl>

    <p v-if="store.counts.total === 0">No evaluations yet. Start by evaluating a property.</p>
    <section v-else aria-labelledby="recent-h">
      <h2 id="recent-h">Recent evaluations</h2>
      <ul>
        <li v-for="item in store.items.slice(0, 5)" :key="item.id">
          <RouterLink :to="stepPath(item.id, item.current_step)">{{ item.name }}</RouterLink>
          <span v-if="item.address"> - {{ item.address }}</span>
          - {{ item.complete ? 'Complete' : 'In progress' }}
        </li>
      </ul>
    </section>
  </template>

  <LocalMetricsPanel />
</template>
