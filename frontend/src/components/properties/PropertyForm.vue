<script setup lang="ts">
import { reactive, ref } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'

import { createProperty, updateProperty, type Property } from '@/api/client'

const props = defineProps<{ initial?: Property }>()
const emit = defineEmits<{ saved: [Property]; cancel: [] }>()

const form = reactive({
  name: props.initial?.name ?? '',
  address: props.initial?.address ?? '',
  property_type: props.initial?.property_type ?? '',
  notes: props.initial?.notes ?? '',
})
const submitted = ref(false)
const saving = ref(false)
const formError = ref('')

const errors = () => ({
  name: form.name.trim() ? '' : 'Name is required.',
  address: form.address.trim() ? '' : 'Address is required.',
})

async function submit() {
  submitted.value = true
  formError.value = ''
  const e = errors()
  if (e.name || e.address) return
  const body = {
    name: form.name.trim(),
    address: form.address.trim(),
    property_type: form.property_type.trim() || null,
    notes: form.notes.trim() || null,
  }
  saving.value = true
  try {
    emit('saved', props.initial ? await updateProperty(props.initial.id, body) : await createProperty(body))
  } catch {
    formError.value = 'Could not save. Check the values and try again.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <form novalidate class="form-card" @submit.prevent="submit">
    <Message v-if="formError" severity="error" role="alert">{{ formError }}</Message>
    <div class="field">
      <label for="prop-name">Name</label>
      <InputText id="prop-name" v-model="form.name" data-testid="property-name" maxlength="200" :invalid="submitted && !!errors().name" :aria-invalid="submitted && !!errors().name" :aria-describedby="submitted && errors().name ? 'prop-name-err' : undefined" />
      <small v-if="submitted && errors().name" id="prop-name-err" role="alert">{{ errors().name }}</small>
    </div>
    <div class="field">
      <label for="prop-address">Address</label>
      <InputText id="prop-address" v-model="form.address" data-testid="property-address" maxlength="500" :invalid="submitted && !!errors().address" :aria-invalid="submitted && !!errors().address" :aria-describedby="submitted && errors().address ? 'prop-address-err' : undefined" />
      <small v-if="submitted && errors().address" id="prop-address-err" role="alert">{{ errors().address }}</small>
    </div>
    <div class="field">
      <label for="prop-type">Property type (optional)</label>
      <InputText id="prop-type" v-model="form.property_type" data-testid="property-type" maxlength="100" />
    </div>
    <div class="field">
      <label for="prop-notes">Notes (optional)</label>
      <Textarea id="prop-notes" v-model="form.notes" data-testid="property-notes" rows="3" maxlength="2000" />
    </div>
    <div class="form-actions">
      <Button type="submit" data-testid="property-save" :label="initial ? 'Save changes' : 'Create property'" :loading="saving" />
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
.form-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
</style>
