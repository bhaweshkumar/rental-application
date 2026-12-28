<script setup lang="ts">
import { RouterLink } from 'vue-router'
import { ref } from 'vue'

import CrmImport from '@/components/CrmImport.vue'

const imported = ref(false)
</script>

<template>
  <h1>Import deals</h1>
  <p class="page-lede">Bring in deals from a CRM export or a property list.</p>
  <CrmImport @imported="imported = true" />
  <p v-if="imported"><RouterLink :to="{ name: 'deals' }">Back to Deals</RouterLink></p>
</template>
