<script setup lang="ts">
import { computed } from 'vue'

import { formatCurrency } from '@/format'

// Values are passed through from the API; only bar geometry is derived here.
const props = defineProps<{ allIn: number | null; arv: number | null; equity: number | null }>()
const show = computed(() => props.allIn !== null && props.arv !== null)
const max = computed(() => Math.max(props.allIn ?? 0, props.arv ?? 0, 1))
const pct = (n: number | null) => `${Math.max(0, Math.min(100, ((n ?? 0) / max.value) * 100))}%`
const captured = computed(() => (props.equity ?? 0) > 0)
// Trapped = the part of ARV that only repays the all-in cost; captured = ARV above it.
const trapped = computed(() => Math.min(props.allIn ?? 0, props.arv ?? 0))
const summary = computed(
  () => `All-in cost ${formatCurrency(props.allIn)}, ARV ${formatCurrency(props.arv)}, equity capture ${props.equity === null ? 'unavailable' : formatCurrency(props.equity)}.`,
)
</script>

<template>
  <figure v-if="show" class="chart" data-testid="va-chart">
    <figcaption>All-in cost versus ARV</figcaption>
    <div role="img" :aria-label="summary" class="bars">
      <div class="bar-row">
        <span class="lbl">All-in cost</span>
        <span class="track"><span class="seg trapped" :style="{ width: pct(allIn) }" /></span>
      </div>
      <div class="bar-row">
        <span class="lbl">ARV</span>
        <span class="track">
          <span class="seg trapped" :style="{ width: pct(trapped) }" />
          <span v-if="captured" class="seg captured" :style="{ width: pct(equity) }" />
        </span>
      </div>
    </div>
    <p class="legend">
      <span class="sw trapped" aria-hidden="true" /> Trapped (all-in cost)
      <template v-if="captured"><span class="sw captured" aria-hidden="true" /> Captured (equity above all-in cost, hatched)</template>
    </p>
    <p v-if="!captured" data-testid="no-equity">No equity captured: ARV is not above all-in cost.</p>
    <table data-testid="va-chart-table">
      <caption class="sr-only">Chart values</caption>
      <tbody>
        <tr><th scope="row">All-in cost</th><td data-testid="chart-all-in">{{ formatCurrency(allIn) }}</td></tr>
        <tr><th scope="row">ARV</th><td data-testid="chart-arv">{{ formatCurrency(arv) }}</td></tr>
        <tr><th scope="row">Equity capture</th><td data-testid="chart-equity">{{ equity === null ? 'Unavailable' : formatCurrency(equity) }}</td></tr>
      </tbody>
    </table>
  </figure>
</template>

<style scoped>
.chart { margin: 1rem 0; padding: 0; }
.bar-row { display: flex; align-items: center; gap: 0.5rem; margin: 0.4rem 0; }
.lbl { width: 6rem; font-weight: 600; }
.track { flex: 1; display: flex; height: 1.5rem; background: #f1f5f9; border: 1px solid #94a3b8; }
.seg { display: block; height: 100%; }
.trapped, .sw.trapped { background: #1e3a8a; }
.captured, .sw.captured { background: repeating-linear-gradient(45deg, #166534, #166534 4px, #bbf7d0 4px, #bbf7d0 8px); border-left: 2px solid #052e16; }
.sw { display: inline-block; width: 1rem; height: 1rem; vertical-align: middle; border: 1px solid #0f172a; }
.legend { color: #334155; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
table { border-collapse: collapse; }
th { text-align: left; padding-right: 1rem; }
</style>
