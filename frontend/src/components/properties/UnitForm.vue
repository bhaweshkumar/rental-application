<script setup lang="ts">
import { reactive, ref } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import { ApiError, createUnit, updateUnit, type Unit } from '@/api/client'

const props = defineProps<{ propertyId: string; initial?: Unit }>()
const emit = defineEmits<{ saved: [Unit]; cancel: [] }>()

const show = (n: number | null | undefined) => (n === null || n === undefined ? '' : String(n))
const form = reactive({
  label: props.initial?.label ?? '',
  beds: show(props.initial?.beds),
  baths: show(props.initial?.baths),
  sq_ft: show(props.initial?.sq_ft),
  target_rent: show(props.initial?.target_rent),
  notes: props.initial?.notes ?? '',
})
const submitted = ref(false)
const saving = ref(false)
const formError = ref('')

// '' is "not given" (null); anything else must parse to a finite number.
const num = (s: string): number | null | typeof NaN => (s.trim() === '' ? null : Number(s))
const bad = (v: number | null) => v !== null && !Number.isFinite(v)

function check() {
  const beds = num(form.beds), baths = num(form.baths), sq = num(form.sq_ft), rent = num(form.target_rent)
  const errors: Record<string, string> = {}
  if (!form.label.trim()) errors.label = 'Label is required.'
  if (bad(beds) || (beds !== null && (beds < 0 || beds > 100 || !Number.isInteger(beds)))) errors.beds = 'Beds must be a whole number from 0 to 100.'
  if (bad(baths) || (baths !== null && (baths < 0 || baths > 100))) errors.baths = 'Baths must be from 0 to 100.'
  if (bad(sq) || (sq !== null && (sq <= 0 || sq > 10_000_000 || !Number.isInteger(sq)))) errors.sq_ft = 'Square feet must be greater than zero, up to 10,000,000.'
  if (bad(rent)) errors.target_rent = 'Target rent must be a number.'
  else if (rent !== null && (rent < 0 || rent > 1e12)) errors.target_rent = 'Target rent must be between zero and 1,000,000,000,000.'
  return { errors, beds, baths, sq, rent }
}

async function submit() {
  submitted.value = true
  formError.value = ''
  const { errors, beds, baths, sq, rent } = check()
  if (Object.keys(errors).length) return
  const body = { label: form.label.trim(), beds, baths, sq_ft: sq, target_rent: rent, notes: form.notes.trim() || null }
  saving.value = true
  try {
    emit('saved', props.initial ? await updateUnit(props.initial.id, body) : await createUnit(props.propertyId, body))
  } catch (e) {
    formError.value = e instanceof ApiError && e.status === 409 ? 'A unit with this label already exists.' : 'Could not save. Check the values and try again.'
  } finally {
    saving.value = false
  }
}

const err = (k: string) => (submitted.value ? check().errors[k] : undefined)
</script>

<template>
  <form novalidate class="form-card" @submit.prevent="submit">
    <Message v-if="formError" severity="error" role="alert">{{ formError }}</Message>
    <div class="field">
      <label for="unit-label">Label</label>
      <InputText id="unit-label" v-model="form.label" data-testid="unit-label" maxlength="60" :invalid="!!err('label')" :aria-invalid="!!err('label')" :aria-describedby="err('label') ? 'unit-label-err' : undefined" />
      <small v-if="err('label')" id="unit-label-err" role="alert">{{ err('label') }}</small>
    </div>
    <div class="row">
      <div class="field">
        <label for="unit-beds">Beds</label>
        <InputText id="unit-beds" v-model="form.beds" data-testid="unit-beds" inputmode="numeric" :invalid="!!err('beds')" :aria-invalid="!!err('beds')" :aria-describedby="err('beds') ? 'unit-beds-err' : undefined" />
        <small v-if="err('beds')" id="unit-beds-err" role="alert">{{ err('beds') }}</small>
      </div>
      <div class="field">
        <label for="unit-baths">Baths</label>
        <InputText id="unit-baths" v-model="form.baths" data-testid="unit-baths" inputmode="decimal" :invalid="!!err('baths')" :aria-invalid="!!err('baths')" :aria-describedby="err('baths') ? 'unit-baths-err' : undefined" />
        <small v-if="err('baths')" id="unit-baths-err" role="alert">{{ err('baths') }}</small>
      </div>
      <div class="field">
        <label for="unit-sqft">Square feet</label>
        <InputText id="unit-sqft" v-model="form.sq_ft" data-testid="unit-sqft" inputmode="numeric" :invalid="!!err('sq_ft')" :aria-invalid="!!err('sq_ft')" :aria-describedby="err('sq_ft') ? 'unit-sqft-err' : undefined" />
        <small v-if="err('sq_ft')" id="unit-sqft-err" role="alert">{{ err('sq_ft') }}</small>
      </div>
    </div>
    <div class="field">
      <label for="unit-rent">Target rent per month, USD (optional)</label>
      <InputText id="unit-rent" v-model="form.target_rent" data-testid="unit-rent" inputmode="decimal" :invalid="!!err('target_rent')" :aria-invalid="!!err('target_rent')" :aria-describedby="err('target_rent') ? 'unit-rent-err' : undefined" />
      <small v-if="err('target_rent')" id="unit-rent-err" role="alert">{{ err('target_rent') }}</small>
    </div>
    <div class="form-actions">
      <Button type="submit" data-testid="unit-save" :label="initial ? 'Save changes' : 'Add unit'" :loading="saving" />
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
.row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 9rem), 1fr));
  gap: var(--space-4);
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
.form-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
</style>
