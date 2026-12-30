<script setup lang="ts">
import { reactive, ref } from 'vue'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'

import { ApiError, createLease, updateLease, type Lease } from '@/api/client'

const props = defineProps<{ unitId: string; lease?: Lease }>()
const emit = defineEmits<{ saved: [Lease]; cancel: []; conflict: [] }>()

const l = props.lease
const form = reactive({
  name: l?.tenant_name ?? '',
  email: l?.tenant_email ?? '',
  phone: l?.tenant_phone ?? '',
  start: l?.start_on ?? '',
  end: l?.end_on ?? '',
  mtm: l?.month_to_month ?? false,
  rent: l ? String(l.monthly_rent) : '',
  deposit: l ? String(l.security_deposit) : '0',
  notes: l?.notes ?? '',
})
const submitted = ref(false)
const saving = ref(false)
const formError = ref('')

// plain decimals only: Number() alone accepts '0x10', '1e3' and 'Infinity'
const num = (s: string) => (/^(\d+\.?\d*|\.\d+)$/.test(s.trim()) ? Number(s) : NaN)
const errors = () => ({
  name: form.name.trim() && form.name.trim().length <= 200 ? '' : 'Tenant name is required, at most 200 characters.',
  email: form.email.trim().length <= 254 ? '' : 'Email must be at most 254 characters.',
  phone: form.phone.trim().length <= 40 ? '' : 'Phone must be at most 40 characters.',
  start: form.start ? '' : 'Start date is required.',
  end: form.mtm || (form.end && form.end > form.start) ? '' : 'End date is required and must be after the start date.',
  rent: num(form.rent) > 0 && num(form.rent) <= 1e12 ? '' : 'Monthly rent must be greater than zero and at most 1,000,000,000,000.',
  deposit: num(form.deposit) >= 0 && num(form.deposit) <= 1e12 ? '' : 'Deposit must be between 0 and 1,000,000,000,000.',
  notes: form.notes.length <= 2000 ? '' : 'Notes must be at most 2000 characters.',
})
const FIELDS = ['name', 'email', 'phone', 'start', 'end', 'rent', 'deposit', 'notes'] as const
const bad = (k: (typeof FIELDS)[number]) => submitted.value && !!errors()[k]

async function submit() {
  if (saving.value) return
  submitted.value = true
  formError.value = ''
  if (FIELDS.some((k) => errors()[k])) return
  saving.value = true
  const body = {
    tenant_name: form.name.trim(),
    tenant_email: form.email.trim() || null,
    tenant_phone: form.phone.trim() || null,
    start_on: form.start,
    end_on: form.mtm ? null : form.end,
    month_to_month: form.mtm,
    monthly_rent: num(form.rent),
    security_deposit: num(form.deposit),
    notes: form.notes.trim() || null,
  }
  try {
    emit('saved', props.lease ? await updateLease(props.lease.id, body) : await createLease(props.unitId, body))
  } catch (err) {
    if (err instanceof ApiError && err.status === 409) {
      formError.value = 'This lease or unit changed elsewhere. The page was refreshed.'
      emit('conflict')
    } else {
      formError.value = 'Could not save. Check the values and try again.'
    }
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <form novalidate class="form-card" data-testid="lease-form" @submit.prevent="submit">
    <Message v-if="formError" severity="error" role="alert">{{ formError }}</Message>
    <div class="field">
      <label for="lease-name">Tenant name</label>
      <InputText id="lease-name" v-model="form.name" data-testid="lease-name" :invalid="bad('name')" :aria-invalid="bad('name')" :aria-describedby="bad('name') ? 'lease-name-err' : undefined" />
      <small v-if="bad('name')" id="lease-name-err" role="alert">{{ errors().name }}</small>
    </div>
    <div class="field">
      <label for="lease-email">Tenant email (optional)</label>
      <InputText id="lease-email" v-model="form.email" data-testid="lease-email" type="email" :invalid="bad('email')" :aria-invalid="bad('email')" :aria-describedby="bad('email') ? 'lease-email-err' : undefined" />
      <small v-if="bad('email')" id="lease-email-err" role="alert">{{ errors().email }}</small>
    </div>
    <div class="field">
      <label for="lease-phone">Tenant phone (optional)</label>
      <InputText id="lease-phone" v-model="form.phone" data-testid="lease-phone" type="tel" :invalid="bad('phone')" :aria-invalid="bad('phone')" :aria-describedby="bad('phone') ? 'lease-phone-err' : undefined" />
      <small v-if="bad('phone')" id="lease-phone-err" role="alert">{{ errors().phone }}</small>
    </div>
    <div class="field">
      <label for="lease-start">Start date</label>
      <InputText id="lease-start" v-model="form.start" data-testid="lease-start" type="date" :invalid="bad('start')" :aria-invalid="bad('start')" :aria-describedby="bad('start') ? 'lease-start-err' : undefined" />
      <small v-if="bad('start')" id="lease-start-err" role="alert">{{ errors().start }}</small>
    </div>
    <div class="field check">
      <input id="lease-mtm" v-model="form.mtm" data-testid="lease-mtm" type="checkbox" />
      <label for="lease-mtm">Month-to-month (no end date)</label>
    </div>
    <div v-if="!form.mtm" class="field">
      <label for="lease-end">End date</label>
      <InputText id="lease-end" v-model="form.end" data-testid="lease-end" type="date" :invalid="bad('end')" :aria-invalid="bad('end')" :aria-describedby="bad('end') ? 'lease-end-err' : undefined" />
      <small v-if="bad('end')" id="lease-end-err" role="alert">{{ errors().end }}</small>
    </div>
    <div class="field">
      <label for="lease-rent">Monthly rent, USD</label>
      <InputText id="lease-rent" v-model="form.rent" data-testid="lease-rent" inputmode="decimal" :invalid="bad('rent')" :aria-invalid="bad('rent')" :aria-describedby="bad('rent') ? 'lease-rent-err' : undefined" />
      <small v-if="bad('rent')" id="lease-rent-err" role="alert">{{ errors().rent }}</small>
    </div>
    <div class="field">
      <label for="lease-deposit">Security deposit, USD</label>
      <InputText id="lease-deposit" v-model="form.deposit" data-testid="lease-deposit" inputmode="decimal" :invalid="bad('deposit')" :aria-invalid="bad('deposit')" :aria-describedby="bad('deposit') ? 'lease-deposit-err' : undefined" />
      <small v-if="bad('deposit')" id="lease-deposit-err" role="alert">{{ errors().deposit }}</small>
    </div>
    <div class="field">
      <label for="lease-notes">Notes (optional)</label>
      <Textarea id="lease-notes" v-model="form.notes" data-testid="lease-notes" rows="3" :invalid="bad('notes')" :aria-invalid="bad('notes')" :aria-describedby="bad('notes') ? 'lease-notes-err' : undefined" />
      <small v-if="bad('notes')" id="lease-notes-err" role="alert">{{ errors().notes }}</small>
    </div>
    <p class="hint">This is a record for tracking. It is not a legal lease document and not legal advice.</p>
    <div class="form-actions">
      <Button type="submit" data-testid="lease-save" :label="lease ? 'Save lease' : 'Create lease'" :loading="saving" />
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
.field.check {
  display: flex;
  align-items: center;
  gap: var(--space-2);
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
