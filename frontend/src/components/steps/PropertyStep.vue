<script setup lang="ts">
import FieldInput from '@/components/FieldInput.vue'
import { FIELDS } from '@/stepFields'
</script>

<template>
  <section aria-labelledby="step-title">
    <p>Facts about the property and the purchase. Values are estimates for decision support.</p>
    <FieldInput v-for="f in FIELDS.property" :key="f.key" :field="f" />
  </section>
</template>
