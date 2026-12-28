<script setup lang="ts">
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'

import EmptyState from '@/components/ui/EmptyState.vue'
</script>

<template>
  <h1>Page not found</h1>
  <EmptyState title="This page does not exist" description="Use the navigation to return to Home.">
    <template #action>
      <RouterLink to="/app" custom v-slot="{ navigate, href }">
        <Button as="a" :href="href" label="Go to Home" @click="navigate" />
      </RouterLink>
    </template>
  </EmptyState>
</template>
