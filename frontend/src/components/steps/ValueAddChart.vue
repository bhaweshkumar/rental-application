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
.chart { margin: var(--space-4) 0; padding: 0; }
.bar-row { display: flex; align-items: center; gap: var(--space-2); margin: var(--space-2) 0; }
.lbl { width: 6rem; font-weight: 600; }
.track { flex: 1; display: flex; height: var(--space-5); background: var(--p-surface-100); border: 1px solid var(--p-surface-400); }
.seg { display: block; height: 100%; }
.trapped, .sw.trapped { background: var(--status-info-text); }
.captured, .sw.captured { background: repeating-linear-gradient(45deg, var(--status-success-text), var(--status-success-text) 4px, var(--status-success-surface) 4px, var(--status-success-surface) 8px); border-left: 2px solid var(--status-success-text); }
.sw { display: inline-block; width: var(--space-4); height: var(--space-4); vertical-align: middle; border: 1px solid var(--p-surface-900); }
.legend { color: var(--p-surface-700); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
table { border-collapse: collapse; }
th { text-align: left; padding-right: var(--space-4); }
</style>
