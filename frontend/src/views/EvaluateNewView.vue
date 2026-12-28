<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import { ApiError, listStrategies, type ApiErrorDetail, type StrategyInfo } from '@/api/client'
import StrategyPicker from '@/components/StrategyPicker.vue'
import { useEvaluationsStore } from '@/stores/evaluations'

const store = useEvaluationsStore()
const router = useRouter()
const name = ref('')
const address = ref('')
const submitting = ref(false)
const formError = ref<string | null>(null)
const apiFieldErrors = ref<Record<string, string>>({})
const submitted = ref(false)
const strategies = ref<StrategyInfo[]>([])
const strategy = ref('ltr')
const strategiesLoaded = ref(false)

// The enabled list comes from the API. If it cannot load, a notice shows and the server default (ltr) applies.
onMounted(async () => {
  try {
    strategies.value = await listStrategies()
  } catch {
    strategies.value = []
  } finally {
    strategiesLoaded.value = true
  }
})

// Bounds mirror EvaluationCreate: name 1..120, address 1..300.
const errors = computed(() => ({
  name: !name.value.trim() ? 'Enter an evaluation name.' : name.value.length > 120 ? 'Name must be 120 characters or fewer.' : apiFieldErrors.value.name,
  address:
    !address.value.trim() ? 'Enter the property address.' : address.value.length > 300 ? 'Address must be 300 characters or fewer.' : apiFieldErrors.value.address,
}))

async function submit() {
  submitted.value = true
  formError.value = null
  apiFieldErrors.value = {}
  if (errors.value.name || errors.value.address) return
  submitting.value = true
  try {
    const created = await store.create({
      name: name.value.trim(),
      address: address.value.trim(),
      ...(strategy.value !== 'ltr' ? { strategy: strategy.value as 'flip' | 'wholesale' | 'str' | 'multifamily' } : {}), // ltr is the server default
    })
    await router.push(`/app/deals/${created.id}/property`)
  } catch (e) {
    if (e instanceof ApiError && e.status === 422 && e.detail.length) {
      e.detail.forEach((d: ApiErrorDetail) => {
        if (d.field === 'name' || d.field === 'address') apiFieldErrors.value[d.field] = d.message ?? 'Invalid value.'
      })
    }
    if (!Object.keys(apiFieldErrors.value).length) {
      formError.value = e instanceof ApiError ? e.message : 'Could not create the evaluation.'
    }
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <h1>New analysis</h1>
  <p class="page-lede">Start a full evaluation, or get a quick verdict first.</p>
  <p>
    <RouterLink to="/app/deals/quick" custom v-slot="{ navigate, href }">
      <Button as="a" :href="href" label="Quick verdict (about 1 minute)" severity="secondary" data-testid="quick-link" @click="navigate" />
    </RouterLink>
  </p>
  <Message v-if="formError" severity="error" role="alert">{{ formError }}</Message>
  <form novalidate class="form-card" @submit.prevent="submit">
    <div class="field">
      <label for="eval-name">Evaluation name</label>
      <InputText
        id="eval-name"
        v-model="name"
        required
        maxlength="120"
        :invalid="submitted && !!errors.name"
        :aria-invalid="submitted && !!errors.name"
        :aria-describedby="submitted && errors.name ? 'eval-name-err' : undefined"
      />
      <small v-if="submitted && errors.name" id="eval-name-err" role="alert">{{ errors.name }}</small>
    </div>
    <div class="field">
      <label for="eval-address">Property address</label>
      <InputText
        id="eval-address"
        v-model="address"
        required
        maxlength="300"
        :invalid="submitted && !!errors.address"
        :aria-invalid="submitted && !!errors.address"
        :aria-describedby="submitted && errors.address ? 'eval-address-err' : undefined"
      />
      <small v-if="submitted && errors.address" id="eval-address-err" role="alert">{{ errors.address }}</small>
    </div>
    <StrategyPicker v-if="strategies.length" v-model="strategy" :strategies="strategies" />
    <p v-if="strategiesLoaded && !strategies.length" role="status" data-testid="strategy-notice">
      Strategy list unavailable. Creating a long-term rental.
    </p>
    <Button type="submit" label="Start evaluation" :loading="submitting" />
  </form>
</template>

<style scoped>
.form-card {
  max-width: 40rem;
  padding: var(--card-padding);
  background: var(--color-surface);
  border: var(--border);
  border-radius: var(--radius-card);
}
@media (max-width: 768px) {
  .form-card {
    padding: var(--space-4);
  }
}
.field {
  display: grid;
  gap: var(--space-1);
  margin-bottom: var(--space-4);
}
.field label {
  font-size: var(--text-sm);
  font-weight: 500;
}
.field :deep(.p-inputtext) {
  width: 100%;
}
.field small {
  color: var(--status-danger-text);
  font-weight: 600;
}
.form-card :deep(.p-button[type='submit']) {
  margin-top: var(--space-4);
}
</style>
