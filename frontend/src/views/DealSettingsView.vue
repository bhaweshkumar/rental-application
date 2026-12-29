<script setup lang="ts">
// Phase 25 (REQ-2604): default targets for evaluations that set none. The frontend sends the typed number and computes no money (ADR-6).
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'

import { ApiError, getCriteriaDefaults, putCriteriaDefaults, type CriteriaDefaults } from '@/api/client'
import PageSection from '@/components/ui/PageSection.vue'
import { formatCurrency, formatRatio } from '@/format'
import { parseNumber } from '@/stepFields'

type Key = 'monthly_cash_flow_target' | 'dscr_target'
const FIELDS: { key: Key; label: string; max: number; builtIn: (c: CriteriaDefaults) => string }[] = [
  { key: 'monthly_cash_flow_target', label: 'Monthly cash flow target (US dollars per month)', max: 1e12, builtIn: (c) => formatCurrency(c.built_in.monthly_cash_flow_target) ?? '' },
  { key: 'dscr_target', label: 'DSCR target (ratio)', max: 100, builtIn: (c) => formatRatio(c.built_in.dscr_target) ?? '' },
]

const state = ref<CriteriaDefaults | null>(null)
const text = ref<Record<Key, string>>({ monthly_cash_flow_target: '', dscr_target: '' })
const errors = ref<Record<Key, string>>({ monthly_cash_flow_target: '', dscr_target: '' })
const loadError = ref('')
const status = ref('')
const saving = ref(false)

const toText = (n: number | null) => (n === null ? '' : String(n))
function apply(d: CriteriaDefaults) {
  state.value = d
  text.value = { monthly_cash_flow_target: toText(d.monthly_cash_flow_target), dscr_target: toText(d.dscr_target) }
}
async function load() {
  loadError.value = ''
  try {
    apply(await getCriteriaDefaults())
  } catch {
    loadError.value = 'Could not load your default targets. Analysis still uses the built-in targets.'
  }
}
onMounted(load)

function parse(f: (typeof FIELDS)[number]): { ok: boolean; value: number | null } {
  const n = parseNumber(text.value[f.key])
  if (n === null) return { ok: true, value: null }
  if (!Number.isFinite(n) || n < 0 || n > f.max) {
    errors.value[f.key] = `Enter a value from 0 to ${f.max}.`
    return { ok: false, value: null }
  }
  return { ok: true, value: n }
}

async function save() {
  if (saving.value) return
  status.value = ''
  errors.value = { monthly_cash_flow_target: '', dscr_target: '' }
  const cf = parse(FIELDS[0]!)
  const dscr = parse(FIELDS[1]!)
  if (!cf.ok || !dscr.ok) return
  saving.value = true
  try {
    apply(await putCriteriaDefaults({ monthly_cash_flow_target: cf.value, dscr_target: dscr.value }))
    status.value = 'Default targets saved.'
  } catch (e) {
    // A failed save keeps the typed text.
    if (e instanceof ApiError && e.status === 422) {
      for (const d of e.detail) {
        const f = FIELDS.find((x) => d.field?.endsWith(x.key))
        if (f) errors.value[f.key] = d.message ?? 'This value is not valid.'
      }
    }
    if (!Object.values(errors.value).some(Boolean)) status.value = 'Could not save. Your typed values are kept; try again.'
  } finally {
    saving.value = false
  }
}
const resetField = (k: Key) => {
  text.value[k] = ''
  errors.value[k] = ''
  status.value = ''
}
</script>

<template>
  <h1>Deal settings</h1>
  <p class="page-lede">Default targets for new evaluations.</p>
  <p>
    <RouterLink to="/app/deals" custom v-slot="{ navigate, href }"><Button as="a" :href="href" label="Back to Deals" severity="secondary" @click="navigate" /></RouterLink>
  </p>
  <PageSection title="Default criteria" id="defaults">
    <p>
      These targets apply to evaluations that do not set their own. Leave a field empty to use the built-in target. Saved analyses and recorded
      decisions keep the targets they were saved with. Targets are estimates for decision support, not advice.
    </p>
    <p v-if="loadError" role="alert" data-testid="load-error">
      {{ loadError }} <Button type="button" label="Retry" size="small" @click="load" />
    </p>
    <form v-else-if="state" novalidate @submit.prevent="save">
      <div v-for="f in FIELDS" :key="f.key" class="field" :data-testid="`field-${f.key}`">
        <label :for="`ds-${f.key}`">{{ f.label }}</label>
        <InputText
          :id="`ds-${f.key}`"
          v-model="text[f.key]"
          @input="status = ''"
          inputmode="decimal"
          autocomplete="off"
          :placeholder="f.builtIn(state)"
          :aria-describedby="`ds-${f.key}-help${errors[f.key] ? ` ds-${f.key}-err` : ''}`"
          :invalid="!!errors[f.key]"
          :aria-invalid="errors[f.key] ? 'true' : undefined"
        />
        <small :id="`ds-${f.key}-help`">Built-in: {{ f.builtIn(state) }}. Empty uses the built-in; 0 is a real target.</small>
        <small v-if="errors[f.key]" :id="`ds-${f.key}-err`" class="field-error">{{ errors[f.key] }}</small>
        <Button type="button" class="reset" label="Reset to built-in" severity="secondary" size="small" :data-testid="`reset-${f.key}`" @click="resetField(f.key)" />
      </div>
      <Button type="submit" label="Save" :disabled="saving" data-testid="save-defaults" />
    </form>
    <p v-else-if="!loadError">Loading…</p>
    <p class="save-status" role="status" data-testid="save-status">{{ status }}</p>
  </PageSection>
</template>

<style scoped>
.field { display: grid; gap: var(--space-1); max-width: 32rem; margin-bottom: var(--space-4); }
label { font-weight: 500; font-size: var(--text-sm); }
.field-error { color: var(--status-danger-text); font-weight: 600; }
.field-error::before { content: 'Error: '; }
.reset { justify-self: start; }
</style>
