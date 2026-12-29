<script setup lang="ts">
import { reactive, ref } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'

import { ApiError, createListing, type Listing } from '@/api/client'

const props = defineProps<{ unitId: string }>()
const emit = defineEmits<{ saved: [Listing]; cancel: [] }>()

const form = reactive({ rent: '', available: '', channels: '', description: '' })
const submitted = ref(false)
const saving = ref(false)
const formError = ref('')

const rent = () => (form.rent.trim() === '' ? NaN : Number(form.rent))
const errors = () => ({
  rent: Number.isFinite(rent()) && rent() > 0 ? '' : 'Asking rent must be greater than zero.',
  available: form.available ? '' : 'Available date is required.',
})

async function submit() {
  submitted.value = true
  formError.value = ''
  const e = errors()
  if (e.rent || e.available) return
  saving.value = true
  try {
    emit('saved', await createListing(props.unitId, {
      asking_rent: rent(),
      available_on: form.available,
      channels: form.channels.split(',').map((c) => c.trim()).filter(Boolean),
      description: form.description.trim() || null,
    }))
  } catch (err) {
    formError.value = err instanceof ApiError && err.status === 409 ? 'This unit already has an active listing, or is not available to list.' : 'Could not save. Check the values and try again.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <form novalidate class="form-card" @submit.prevent="submit">
    <Message v-if="formError" severity="error" role="alert">{{ formError }}</Message>
    <div class="field">
      <label for="listing-rent">Asking rent per month, USD</label>
      <InputText id="listing-rent" v-model="form.rent" data-testid="listing-rent" inputmode="decimal" :invalid="submitted && !!errors().rent" :aria-invalid="submitted && !!errors().rent" :aria-describedby="submitted && errors().rent ? 'listing-rent-err' : undefined" />
      <small v-if="submitted && errors().rent" id="listing-rent-err" role="alert">{{ errors().rent }}</small>
    </div>
    <div class="field">
      <label for="listing-available">Available on</label>
      <InputText id="listing-available" v-model="form.available" data-testid="listing-available" type="date" :invalid="submitted && !!errors().available" :aria-invalid="submitted && !!errors().available" :aria-describedby="submitted && errors().available ? 'listing-available-err' : undefined" />
      <small v-if="submitted && errors().available" id="listing-available-err" role="alert">{{ errors().available }}</small>
    </div>
    <div class="field">
      <label for="listing-channels">Posted on (optional, separate sites with commas)</label>
      <InputText id="listing-channels" v-model="form.channels" data-testid="listing-channels" />
    </div>
    <div class="field">
      <label for="listing-description">Description (optional)</label>
      <Textarea id="listing-description" v-model="form.description" data-testid="listing-description" rows="3" maxlength="4000" />
    </div>
    <p class="hint">Asking rent is the amount you enter. It is a record, not a market estimate.</p>
    <div class="form-actions">
      <Button type="submit" data-testid="listing-save" label="Create listing" :loading="saving" />
      <Button type="button" label="Cancel" severity="secondary" @click="emit('cancel')" />
    </div>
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
.field :deep(.p-inputtext),
.field :deep(.p-textarea) {
  width: 100%;
}
.field small {
  color: var(--status-danger-text);
  font-weight: 600;
}
.hint {
  color: var(--color-text-muted);
  font-size: var(--text-sm);
}
.form-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
</style>
