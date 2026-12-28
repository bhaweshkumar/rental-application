<script setup lang="ts">
import { computed } from 'vue'

import FieldInput from '@/components/FieldInput.vue'
import { formatCurrency } from '@/format'
import { DEPRECIATION_FIELDS } from '@/stepFields'
import { useEvaluationStore } from '@/stores/evaluation'

interface Depreciation {
  status: 'available' | 'unavailable' | 'invalid'
  reasons: string[]
  improvement_basis: number | null
  year_1_standard: number | null
  year_1_bonus: number | null
  total_year_1: number | null
  remaining_basis: number | null
  annual_after_year_1: number | null
  label?: string
}

const store = useEvaluationStore()
// Older saved results have no depreciation block: the section then renders nothing.
const d = computed(() => (store.results as { depreciation?: Depreciation }).depreciation)
const updating = computed(() => store.status === 'dirty' || store.status === 'saving')
const money = (n: number | null | undefined) => formatCurrency(n) ?? 'Unavailable'
const enabled = computed(() => ((store.draft as Record<string, unknown>).depreciation as { enable_cost_segregation?: boolean | null } | undefined)?.enable_cost_segregation === true)
const toggle = (e: Event) => store.patchInputs({ depreciation: { enable_cost_segregation: (e.target as HTMLInputElement).checked } })
const FIGURES: [keyof Depreciation, string, string][] = [
  ['improvement_basis', 'Depreciable basis (excludes land)', 'dep-basis'],
  ['year_1_standard', 'Year 1 standard depreciation', 'dep-y1-standard'],
  ['year_1_bonus', 'Year 1 bonus depreciation', 'dep-y1-bonus'],
  ['total_year_1', 'Total year 1 depreciation', 'dep-y1-total'],
  ['remaining_basis', 'Remaining basis for standard depreciation', 'dep-remaining'],
  ['annual_after_year_1', 'Annual standard depreciation after year 1', 'dep-annual'],
]
</script>

<template>
  <section v-if="d" aria-labelledby="dep-h" data-testid="depreciation">
    <h2 id="dep-h">Depreciation</h2>
    <p>
      Estimates only, for planning. {{ d.label ?? 'This is not tax advice.' }} Standard depreciation uses a 27.5-year period.
    </p>

    <fieldset class="inputs">
      <legend>Depreciation assumptions</legend>
      <FieldInput :field="DEPRECIATION_FIELDS[0]!" />
      <div class="field">
        <label><input type="checkbox" data-testid="dep-enable" :checked="enabled" @change="toggle" /> Include cost segregation (off by default)</label>
      </div>
      <template v-if="enabled">
        <p class="muted">Suggestions (15% and 10%) are not applied until you use them. Without saved shares, depreciation stays unavailable.</p>
        <FieldInput :field="DEPRECIATION_FIELDS[1]!" />
        <FieldInput :field="DEPRECIATION_FIELDS[2]!" />
      </template>
    </fieldset>

    <p v-if="updating" role="status">Updating…</p>
    <p v-if="d.status === 'invalid'" role="alert" data-testid="dep-status"><strong>Depreciation invalid.</strong> Check the values above.</p>
    <p v-else-if="d.status === 'unavailable'" role="status" data-testid="dep-status"><strong>Depreciation unavailable.</strong> Some figures cannot be calculated yet.</p>
    <ul v-if="d.reasons.length" data-testid="dep-reasons">
      <li v-for="x in d.reasons" :key="x">{{ x }}</li>
    </ul>

    <dl v-if="d.status !== 'invalid'" class="figures">
      <div v-for="[k, l, id] in FIGURES" :key="id"><dt>{{ l }}</dt><dd :data-testid="id">{{ money(d[k] as number | null) }}</dd></div>
    </dl>
  </section>
</template>

<style scoped>
.muted { color: var(--color-text-muted); }
.inputs { border: 0; padding: 0; margin: 0 0 var(--space-4); }
legend { font-weight: 600; }
.field { margin-bottom: var(--space-4); }
.figures { display: grid; gap: var(--space-3); grid-template-columns: repeat(auto-fill, minmax(14rem, 1fr)); margin: var(--space-4) 0; }
dt { font-weight: 600; }
dd { margin: 0; }
</style>
