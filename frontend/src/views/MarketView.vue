<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { ApiError, getProviderState, lookupMarket, type MarketFigure, type MarketResult, type ProviderState } from '@/api/client'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'

import PageSection from '@/components/ui/PageSection.vue'
import { formatCurrencyWhole, formatNumber, formatTimestamp } from '@/format'

const provider = ref<ProviderState | null>(null)
const hosted = ref(false)
const address = ref('')
const result = ref<MarketResult | null>(null)
const busy = ref(false)
const error = ref('')
const empty = ref(false)
const announce = ref('')

// Fixed texts keyed by the server's codes; provider text is never shown.
const MESSAGES: Record<string, string> = {
  not_found: 'RentCast has no result for this address.',
  invalid_address: 'RentCast could not use this address.',
  auth: 'RentCast rejected the API key.',
  forbidden_or_billing: 'RentCast refused the request (access or billing).',
  rate_limited: 'The RentCast rate limit was reached. Try again later.',
  timeout: 'RentCast did not answer in time.',
  provider_error: 'RentCast reported an error.',
  network: 'RentCast could not be reached.',
  unexpected_response: 'RentCast returned a response that could not be read.',
  MARKET_LOCAL_LIMIT: 'Too many market lookups this hour. Try again later.',
  PROVIDER_NOT_CONFIGURED: 'Add a RentCast key in Settings.',
  PROVIDER_CONSENT_REQUIRED: 'Allow sending addresses to RentCast in Settings.',
}

onMounted(async () => {
  try {
    provider.value = await getProviderState()
  } catch (e) {
    if (e instanceof ApiError && e.code === 'PROVIDER_LOCAL_ONLY') hosted.value = true
    else error.value = 'Could not load provider settings.'
  }
})

const noKey = computed(() => !!provider.value && !provider.value.configured)
const noConsent = computed(() => !!provider.value && provider.value.configured && !provider.value.consent)
const ready = computed(() => !!provider.value?.configured && !!provider.value?.consent)

async function run(refresh: boolean) {
  busy.value = true
  error.value = ''
  empty.value = false
  announce.value = 'Looking up.'
  try {
    result.value = await lookupMarket(address.value, refresh)
    const r = result.value
    announce.value = r.stale_reason ? 'Showing cached figures; RentCast could not be reached.' : 'Lookup finished.'
  } catch (e) {
    result.value = null
    if (e instanceof ApiError && e.code === 'not_found') {
      empty.value = true
      announce.value = 'RentCast has no result for this address.'
    } else {
      error.value = e instanceof ApiError ? (MESSAGES[e.code] ?? 'Request failed.') : 'Request failed.'
      announce.value = ''
    }
  } finally {
    busy.value = false
  }
}

// The server sends the numbers; this only formats them. Unknown is "Unavailable", never 0.
function show(f: MarketFigure): string {
  if (f.value === null) return 'Unavailable'
  if (f.unit === 'usd' || f.unit === 'usd_per_month') return formatCurrencyWhole(f.value) ?? 'Unavailable'
  if (f.unit === 'year') return String(f.value)
  return formatNumber(f.value) ?? 'Unavailable'
}
const UNITS: Record<string, string> = { usd_per_month: 'per month', sqft: 'sq ft' }
const PERIODS: Record<string, string> = { monthly: 'per month', annual: 'per year', point_in_time: 'at a point in time' }
const words = (f: MarketFigure) => [f.unit === 'usd_per_month' ? null : UNITS[f.unit], f.period && !(f.unit === 'usd_per_month') ? PERIODS[f.period] : null, f.unit === 'usd_per_month' ? 'per month' : null].filter(Boolean).join(', ')
const range = (f: MarketFigure) => (f.range_low === null || f.range_high === null ? null : `${formatCurrencyWhole(f.range_low)} to ${formatCurrencyWhole(f.range_high)}`)
const date = (iso: string) => formatTimestamp(iso)
const staleText = computed(() => {
  const r = result.value
  if (!r?.cached) return ''
  const why = r.stale_reason === 'timeout' ? '; RentCast did not answer in time' : r.stale_reason === 'network' ? '; RentCast could not be reached' : ''
  return `Cached, as of ${date(r.as_of ?? '')}${why}`
})
const unavailable = computed(() => result.value?.sections.filter((s) => s.status === 'unavailable') ?? [])
</script>

<template>
  <h1>Market</h1>
  <p class="page-lede">Look up provider estimates for an address. They never change your deal inputs.</p>
  <p class="sr-only" role="status" aria-live="polite" data-testid="market-status">{{ announce }}</p>
  <p v-if="hosted" role="status">Market data is available only when the app runs locally on your computer.</p>
  <p v-else-if="noKey" data-testid="market-no-key">Add a RentCast key in <RouterLink to="/app/settings/integrations">Settings</RouterLink>. No request is made until then.</p>
  <p v-else-if="noConsent" data-testid="market-no-consent">
    Allow sending property addresses to RentCast in <RouterLink to="/app/settings/integrations">Settings</RouterLink>. No request is made until then.
  </p>
  <template v-else-if="ready">
    <PageSection title="Look up an address" id="lookup">
      <form data-testid="market-form" @submit.prevent="run(false)">
        <label for="market-address">Property address</label>
        <InputText id="market-address" v-model="address" data-testid="market-address" maxlength="300" autocomplete="off" required />
        <Button type="submit" label="Look up" :disabled="busy || address.trim().length < 5" />
        <Button v-if="result" type="button" label="Refresh" severity="secondary" data-testid="market-refresh" :disabled="busy" @click="run(true)" />
      </form>
      <p>
        A lookup sends this address to RentCast, a third party, and uses up to 3 requests from your RentCast quota. A refresh uses up to 3 more.
        Cached figures are kept in memory only and are lost when the app restarts.
      </p>
    </PageSection>
    <p v-if="error" role="alert" data-testid="market-error">{{ error }}</p>
    <p v-if="empty" data-testid="market-empty">{{ MESSAGES.not_found }}</p>
    <PageSection v-if="result" title="Figures" id="figures">
      <p v-if="staleText" data-testid="market-cached">{{ staleText }}</p>
      <p v-if="unavailable.length" data-testid="market-partial">
        Some figures are unavailable: {{ unavailable.map((s) => `${s.name} (${MESSAGES[s.code ?? ''] ?? 'unavailable'})`).join('; ') }}
      </p>
      <ul class="market-figures">
        <li v-for="f in result.figures" :key="f.key" :data-testid="`fig-${f.key}`">
          <strong>{{ f.label }}</strong>: <span data-testid="fig-value">{{ show(f) }}</span>
          <template v-if="words(f)"> ({{ words(f) }})</template>
          <template v-if="range(f)">, provider range {{ range(f) }}</template>
          <span class="market-src"> {{ f.source }}, retrieved {{ date(f.as_of) }}{{ f.kind === 'provider_estimate' ? ' (estimate)' : '' }}</span>
        </li>
      </ul>
    </PageSection>
    <p>These are provider estimates for decision support, not appraisals or guaranteed values. They never change your deal inputs.</p>
  </template>
</template>

<style scoped>
.market-figures { list-style: none; padding: 0; }
.market-figures li { padding: var(--space-1, 4px) 0; }
.market-src { color: var(--color-text-muted); }
form { display: flex; flex-wrap: wrap; gap: var(--space-2); align-items: end; }
form label { flex-basis: 100%; font-size: var(--text-sm); font-weight: 500; }
form :deep(.p-inputtext) { flex: 1 1 16rem; min-width: 0; }
</style>
