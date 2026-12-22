<script setup lang="ts">
import FieldInput from '@/components/FieldInput.vue'
import { FIELDS } from '@/stepFields'
</script>

<template>
  <section aria-labelledby="step-title">
    <p>Recurring operating expenses, entered per year or per month as labeled. Mortgage payments are not an operating expense.</p>
    <FieldInput v-for="f in FIELDS.expenses" :key="f.key" :field="f" />
  </section>
</template>
