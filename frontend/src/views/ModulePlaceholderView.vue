<script setup lang="ts">
import { useRoute } from 'vue-router'

import EmptyState from '@/components/ui/EmptyState.vue'

const route = useRoute()
</script>

<template>
  <h1>{{ route.meta.title }}</h1>
  <EmptyState data-testid="module-placeholder" title="Coming soon" description="Coming soon. This module is not built yet." />
</template>
