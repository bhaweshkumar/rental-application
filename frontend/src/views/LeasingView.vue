<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import EmptyState from '@/components/ui/EmptyState.vue'
import KpiGrid from '@/components/ui/KpiGrid.vue'
import KpiTile from '@/components/ui/KpiTile.vue'
import { getLeasesSummary, listLeases, type HubLease, type LeasesSummary } from '@/api/client'
import { formatCurrencyWhole } from '@/format'

// REQ-3503: summary and list load independently; a request token discards stale list responses.
const summary = ref<LeasesSummary | null>(null)
const summaryError = ref(false)
const items = ref<HubLease[]>([])
const total = ref(0)
const loading = ref(true)
const listError = ref(false)
const status = ref<'active' | 'ended' | 'all'>('active')
const expiring = ref('')
const search = ref('')
let token = 0
let timer: ReturnType<typeof setTimeout> | undefined

async function loadSummary() {
  summaryError.value = false
  try {
    summary.value = await getLeasesSummary()
  } catch {
    summaryError.value = true
  }
}
async function loadList() {
  const mine = ++token
  loading.value = true
  listError.value = false
  try {
    const res = await listLeases({
      status: status.value,
      expiring_within: expiring.value ? (Number(expiring.value) as 30 | 60 | 90) : undefined,
      q: search.value.trim() || undefined,
    })
    if (mine !== token) return
    items.value = res.items
    total.value = res.total
  } catch {
    if (mine === token) listError.value = true
  } finally {
    if (mine === token) loading.value = false
  }
}
onMounted(() => { void loadSummary(); void loadList() })
watch([status, expiring], loadList)
watch(search, () => {
  clearTimeout(timer)
  timer = setTimeout(loadList, 300)
})
onBeforeUnmount(() => clearTimeout(timer))

const money = (n: number) => formatCurrencyWhole(n) ?? '-'
function term(l: HubLease) {
  if (l.status === 'ended') return `${l.start_on} to ${l.ended_on}`
  return l.month_to_month ? `${l.start_on}, month-to-month` : `${l.start_on} to ${l.end_on}`
}
function remaining(l: HubLease) {
  if (l.status === 'ended') return 'Ended'
  if (l.month_to_month || l.days_remaining === null) return 'Month-to-month'
  if (l.days_remaining < 0) return 'Expired, still active'
  const d = `${l.days_remaining} day${l.days_remaining === 1 ? '' : 's'}`
  return l.days_remaining <= 30 ? `Ends in ${d}` : d
}
</script>

<template>
  <h1 tabindex="-1">Leasing</h1>
  <p class="page-lede">Figures are owner-entered records for tracking, not accounting, legal, or tax records.</p>

  <template v-if="summaryError">
    <p role="alert" data-testid="leasing-summary-error">Could not load the summary.</p>
    <Button type="button" label="Retry summary" data-testid="leasing-summary-retry" @click="loadSummary" />
  </template>
  <KpiGrid v-else-if="summary" data-testid="leasing-summary">
    <KpiTile label="Active leases" :value="String(summary.active)" />
    <KpiTile label="Expiring in 30 days" :value="String(summary.expiring_30)" />
    <KpiTile label="Monthly rent total" :value="money(summary.monthly_rent_total)" unit="USD per month" />
    <KpiTile label="Deposits held" :value="money(summary.deposits_held_total)" unit="USD" />
    <KpiTile label="Vacant units" :value="String(summary.vacant_units)">
      <RouterLink data-testid="leasing-vacant-link" :to="{ name: 'module-listings' }">View listings</RouterLink>
    </KpiTile>
  </KpiGrid>
  <p v-else role="status">Loading summary…</p>

  <form class="filters" role="search" aria-label="Filter leases" @submit.prevent>
    <label for="leasing-status">Status</label>
    <select id="leasing-status" v-model="status" class="ui-select">
      <option value="active">Active</option>
      <option value="ended">Ended</option>
      <option value="all">All</option>
    </select>
    <label for="leasing-expiring">Expiring</label>
    <select id="leasing-expiring" v-model="expiring" class="ui-select">
      <option value="">Any time</option>
      <option value="30">Within 30 days</option>
      <option value="60">Within 60 days</option>
      <option value="90">Within 90 days</option>
    </select>
    <label for="leasing-search">Search tenant or property</label>
    <input id="leasing-search" v-model="search" type="search" maxlength="100" />
  </form>

  <p v-if="loading" role="status">Loading…</p>
  <template v-else-if="listError">
    <p role="alert" data-testid="leasing-list-error">Could not load leases.</p>
    <Button type="button" label="Retry" data-testid="leasing-list-retry" @click="loadList" />
  </template>
  <EmptyState v-else-if="!items.length" data-testid="leasing-empty" title="No leases match.">
    <template #action><RouterLink :to="{ name: 'module-listings' }">Go to Listings</RouterLink></template>
  </EmptyState>
  <template v-else>
  <p data-testid="leasing-count">Showing {{ items.length }} of {{ total }} leases</p>
  <p v-if="total > items.length" data-testid="leasing-truncated">Only the first {{ items.length }} leases are listed. Narrow the filters or search to see the rest.</p>
  <div class="table-wrap" tabindex="0" role="region" aria-label="Leases list scroll area">
    <table data-testid="leasing-table">
      <caption class="sr-only">Leases, {{ total }} in total</caption>
      <thead>
        <tr><th scope="col">Tenant</th><th scope="col">Property and unit</th><th scope="col">Term</th><th scope="col">Monthly rent</th><th scope="col">Days remaining</th><th scope="col">Status</th></tr>
      </thead>
      <tbody>
        <tr v-for="l in items" :key="l.id">
          <th scope="row">{{ l.tenant_name }}</th>
          <td>
            <RouterLink :to="{ name: 'unit-detail', params: { propertyId: l.property.id, unitId: l.unit.id } }">{{ l.property.name }}, {{ l.unit.name }}</RouterLink>
            <strong v-if="l.property.archived"> Archived</strong>
          </td>
          <td>{{ term(l) }}</td>
          <td class="num">{{ money(l.monthly_rent) }}</td>
          <td>{{ remaining(l) }}</td>
          <td>{{ l.status === 'ended' ? 'Ended' : 'Active' }}</td>
        </tr>
      </tbody>
    </table>
  </div>
  </template>
</template>

<style scoped>
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
.filters { display: flex; flex-wrap: wrap; gap: var(--space-3); align-items: center; margin: var(--space-4) 0; }
.filters input, .filters select { min-height: var(--target-min); max-width: 100%; }
/* The wrapper scrolls on its own, so the page never scrolls sideways. */
.table-wrap { position: relative; max-width: 100%; overflow-x: auto; background: var(--color-surface); border: var(--border); border-radius: var(--radius-card); }
table { border-collapse: collapse; width: 100%; }
th, td { text-align: left; padding: var(--space-3); border-bottom: var(--border); }
thead th { background: var(--p-surface-50); font-size: var(--text-sm); }
</style>
