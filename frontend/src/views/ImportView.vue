<script setup lang="ts">
import { RouterLink } from 'vue-router'
import { ref } from 'vue'

import CrmImport from '@/components/CrmImport.vue'

const imported = ref(false)
</script>

<template>
  <h1>Import deals</h1>
  <CrmImport @imported="imported = true" />
  <p v-if="imported"><RouterLink :to="{ name: 'deals' }">Back to Deals</RouterLink></p>
</template>
