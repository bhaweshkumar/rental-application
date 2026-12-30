<script setup lang="ts">
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'

import ModalDialog from '@/components/ModalDialog.vue'
import PageSection from '@/components/ui/PageSection.vue'
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

import {
  ApiError,
  deleteWebhookSecret,
  generateWebhookSecret,
  getProviderState,
  getWebhookState,
  lookupProvider,
  removeProviderKey,
  saveProviderKey,
  setProviderConsent,
  testProvider,
  type LookupResult,
  type ProviderState,
  type WebhookState,
} from '@/api/client'
import { setShortcutsEnabled, shortcutsEnabled } from '@/composables/useShortcuts'
import { formatCurrencyWhole, formatNumber } from '@/format'

const state = ref<ProviderState | null>(null)
const hosted = ref(false)
const loadError = ref('')
const announce = ref('')
const error = ref('')
const keyInput = ref('')
const testResult = ref('')
const address = ref('')
const result = ref<LookupResult | null>(null)
const confirming = ref<'rotate' | 'delete' | null>(null)
// Results describe the key and consent that produced them; drop them when either changes.
const clearResults = () => {
  result.value = null
  testResult.value = ''
}
const busy = ref(false)
const hook = ref<WebhookState | null>(null)
const newSecret = ref('') // shown once, never stored
const copied = ref('')
const secretBox = ref<HTMLElement | null>(null)
const hookError = ref('')
const genBtn = ref<{ $el: HTMLElement } | null>(null) // a PrimeVue Button instance; $el is the DOM button
onBeforeUnmount(() => {
  newSecret.value = ''
  copied.value = ''
})

// Fixed texts keyed by the server's mapped codes; provider text is never shown.
const MESSAGES: Record<string, string> = {
  not_found: 'RentCast has no result for this address.',
  invalid_address: 'RentCast could not use this address.',
  auth: 'RentCast rejected the API key.',
  forbidden_or_billing: 'RentCast refused the request (access or billing).',
  rate_limited: 'The RentCast rate limit was reached. Try again later.',
  timeout: 'RentCast did not answer in time.',
  provider_error: 'RentCast reported an error.',
  network: 'RentCast could not be reached. Check your connection or proxy certificate settings.',
  unexpected_response: 'RentCast returned a response that could not be read.',
  PROVIDER_NOT_CONFIGURED: 'Save an API key first.',
  PROVIDER_CONSENT_REQUIRED: 'Turn on "Allow sending property addresses to RentCast" first.',
}
const fail = (e: unknown) => {
  error.value = e instanceof ApiError ? (MESSAGES[e.code] ?? e.message) : 'Request failed.'
  announce.value = ''
}

onMounted(async () => {
  try {
    state.value = await getProviderState()
    try {
      hook.value = await getWebhookState()
    } catch {
      hookError.value = 'Could not load webhook settings.'
    }
  } catch (e) {
    if (e instanceof ApiError && e.code === 'PROVIDER_LOCAL_ONLY') hosted.value = true
    else loadError.value = 'Could not load provider settings.'
  }
})

async function run(fn: () => Promise<void>) {
  busy.value = true
  error.value = ''
  try {
    await fn()
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
  }
}
const save = () =>
  run(async () => {
    state.value = await saveProviderKey(keyInput.value)
    clearResults()
    keyInput.value = ''
    announce.value = 'API key saved.'
  })
const remove = () =>
  run(async () => {
    state.value = await removeProviderKey()
    clearResults()
    announce.value = 'API key removed.'
  })
const toggleConsent = async (e: Event) => {
  const box = e.target as HTMLInputElement
  await run(async () => {
    state.value = await setProviderConsent(box.checked)
    if (!state.value.consent) clearResults()
    announce.value = state.value.consent ? 'Sending addresses to RentCast is allowed.' : 'Sending addresses to RentCast is off.'
  })
  box.checked = !!state.value?.consent // a failed save must not leave the box disagreeing with the server
}
const test = () =>
  run(async () => {
    const r = await testProvider()
    testResult.value = r.ok ? 'Connection works: RentCast accepted the key.' : (MESSAGES[r.code ?? ''] ?? 'The test failed.')
    announce.value = testResult.value
  })
const lookup = () =>
  run(async () => {
    result.value = null
    result.value = await lookupProvider(address.value)
    announce.value = 'Lookup finished.'
  })

const generate = () =>
  run(async () => {
    const r = await generateWebhookSecret()
    const { secret, ...st } = r // the secret is kept only for the one display
    newSecret.value = secret
    copied.value = ''
    hook.value = st
    announce.value = 'Webhook secret generated. It is shown once.'
    await nextTick()
    secretBox.value?.focus()
  })
const removeSecret = async () => {
  await run(async () => {
    hook.value = await deleteWebhookSecret()
    newSecret.value = ''
    copied.value = ''
    announce.value = 'Webhook secret deleted. Lead intake is off.'
  })
  await nextTick()
  genBtn.value?.$el.focus() // the Delete button is gone; buttons are enabled again only after run()
}
const askRotate = () => (hook.value?.configured ? (confirming.value = 'rotate') : generate())
async function confirmed() {
  const action = confirming.value
  confirming.value = null
  await nextTick()
  if (action === 'rotate') await generate()
  else if (action === 'delete') await removeSecret()
}
const copy = async () => {
  try {
    await navigator.clipboard.writeText(newSecret.value)
    copied.value = 'Copied.'
  } catch {
    copied.value = 'Could not copy. Select the secret and copy it yourself.'
  }
}
const ready = computed(() => !!state.value?.configured && !!state.value?.consent)
// Unknown is null and reads "Unavailable", never 0.
const show = (v: number | string | null, fmt: (n: number) => string = String) => (v === null || v === undefined ? 'Unavailable' : typeof v === 'number' ? fmt(v) : v)
const money = (n: number) => formatCurrencyWhole(n) ?? ''
const num = (n: number) => formatNumber(n) ?? ''
const range = (lo: number | null, hi: number | null) => (lo === null || hi === null ? 'Unavailable' : `${money(lo)} to ${money(hi)}`)
const PROP_ROWS = [
  ['formatted_address', 'Address'], ['property_type', 'Property type'], ['bedrooms', 'Bedrooms'], ['bathrooms', 'Bathrooms'],
  ['square_feet', 'Square feet'], ['year_built', 'Year built'], ['lot_size', 'Lot size'],
] as const
</script>

<template>
  <h1>Settings</h1>
  <p class="page-lede">Keyboard shortcuts and integrations for this installation.</p>
  <PageSection title="Keyboard shortcuts" id="shortcuts">
    <label class="shortcut-toggle">
      <input type="checkbox" data-testid="shortcuts-toggle" :checked="shortcutsEnabled" @change="setShortcutsEnabled(($event.target as HTMLInputElement).checked)" />
      Single-key shortcuts (g then a letter, n, ?)
    </label>
    <p>Stored on this device only. Cmd or Ctrl+K always works.</p>
  </PageSection>
  <p v-if="hosted" role="status">Provider settings are available only when the app runs locally on your computer.</p>
  <p v-else-if="loadError" role="alert">{{ loadError }}</p>
  <template v-else-if="state">
    <p class="sr-only" role="status" aria-live="polite">{{ announce }}</p>
    <p v-if="error" role="alert">{{ error }}</p>

    <PageSection title="RentCast API key" id="key">
      <p v-if="state.configured">Key saved, ending {{ state.key_hint }}.</p>
      <p v-else>No key saved.</p>
      <form data-testid="key-form" @submit.prevent="save">
        <label for="rc-key">API key</label>
        <InputText id="rc-key" v-model="keyInput" type="password" autocomplete="off" minlength="8" maxlength="200" required />
        <Button type="submit" label="Save key" :disabled="busy || keyInput.length < 8" />
        <Button v-if="state.configured" type="button" label="Remove key" severity="secondary" data-testid="remove-key" :disabled="busy" @click="remove" />
      </form>
      <p>The key is stored in a file on this computer that only you can read. It is never shown again or sent anywhere except RentCast.</p>
    </PageSection>

    <PageSection title="Consent" id="consent">
      <label>
        <input type="checkbox" data-testid="consent" :checked="state.consent" :disabled="busy" @change="toggleConsent" />
        Allow sending property addresses to RentCast
      </label>
      <p>
        When on, a test or lookup sends the property address you enter to RentCast, a third party. Each request counts
        against your RentCast quota and may be billed by RentCast. Nothing is sent while this is off. Results are shown
        only; they are not saved into any evaluation.
      </p>
    </PageSection>

    <PageSection title="Test connection" id="test">
      <p>A test uses one request from your RentCast quota.</p>
      <Button type="button" label="Test connection" data-testid="test-connection" :disabled="busy || !ready" @click="test" />
      <p v-if="testResult" data-testid="test-result">{{ testResult }}</p>
    </PageSection>

    <PageSection title="Lookup preview" id="lookup">
      <p>This lookup sends this address to RentCast and uses up to 3 requests.</p>
      <form data-testid="lookup-form" @submit.prevent="lookup">
        <label for="rc-address">Property address</label>
        <InputText id="rc-address" v-model="address" data-testid="lookup-address" type="text" maxlength="300" autocomplete="off" />
        <Button type="submit" label="Look up" data-testid="lookup-run" :disabled="busy || !ready || address.trim().length < 5" />
      </form>
      <div v-if="result" data-testid="lookup-result">
        <h3>Property record</h3>
        <p v-if="result.property.status === 'unavailable'" data-testid="property-section">{{ MESSAGES[result.property.code] }}</p>
        <dl v-else>
          <template v-for="[k, label] in PROP_ROWS" :key="k">
            <dt>{{ label }}</dt>
            <dd :data-testid="`prop-${k}`">{{ show(result.property.data[k], num) }}</dd>
          </template>
          <dt>Latest annual property tax</dt>
          <dd data-testid="prop-tax">
            {{ show(result.property.data.latest_annual_property_tax, money) }}<template v-if="result.property.data.tax_year !== null"> ({{ result.property.data.tax_year }})</template>
          </dd>
        </dl>
        <template v-for="[key, title] in [['rent', 'Long-term rent estimate (monthly)'], ['value', 'Value estimate']] as const" :key="key">
          <h3>{{ title }}</h3>
          <p v-if="result[key].status === 'unavailable'" :data-testid="`${key}-section`">{{ MESSAGES[result[key].code] }}</p>
          <dl v-else :data-testid="`${key}-section`">
            <dt>Estimate</dt>
            <dd>{{ show(result[key].data.estimate, money) }}</dd>
            <dt>Range</dt>
            <dd :data-testid="`${key}-range`">{{ range(result[key].data.range_low, result[key].data.range_high) }}</dd>
            <dt>Comparables</dt>
            <dd>{{ show(result[key].data.comparable_count, num) }}</dd>
          </dl>
        </template>
        <p>The range is the provider's stated confidence interval, not a guarantee. Values are estimates for decision support, not appraisals. Source: RentCast.</p>
      </div>
    </PageSection>

    <p v-if="hookError" role="alert" data-testid="webhook-error">{{ hookError }}</p>
    <PageSection v-if="hook" title="Webhook lead intake" id="hook" data-testid="webhook-section">
      <p data-testid="webhook-state">
        <template v-if="hook.configured">Intake is on. Secret ending {{ hook.key_hint }}.</template>
        <template v-else>Intake is off. No secret is set.</template>
      </p>
      <p>Endpoint path: <code data-testid="webhook-endpoint">{{ hook.endpoint }}</code>. Send JSON with the header <code>X-Webhook-Secret</code>.</p>
      <div v-if="newSecret" role="group" aria-label="New webhook secret">
        <p><strong>Copy this secret now. It cannot be shown again.</strong></p>
        <code ref="secretBox" tabindex="-1" data-testid="webhook-secret">{{ newSecret }}</code>
        <Button type="button" label="Copy secret" severity="secondary" data-testid="webhook-copy" @click="copy" />
        <span v-if="copied" role="status">{{ copied }}</span>
      </div>
      <Button ref="genBtn" type="button" :label="hook.configured ? 'Rotate secret' : 'Generate secret'" data-testid="webhook-generate" :disabled="busy" @click="askRotate" />
      <Button v-if="hook.configured" type="button" label="Delete secret" severity="danger" data-testid="webhook-delete" :disabled="busy" @click="confirming = 'delete'" />
      <p>This app does not expose itself publicly. It listens on this computer only. To receive leads from a service such as Zapier or Make.com you must open your own tunnel, and then the secret is the only protection. Rotating the secret stops the old one at once.</p>
      <ModalDialog :open="confirming !== null" :title="confirming === 'delete' ? 'Delete webhook secret?' : 'Rotate webhook secret?'" @close="confirming = null">
        <p v-if="confirming === 'delete'">Lead intake stops at once, and every service using this secret will be rejected until you generate a new one. This cannot be undone.</p>
        <p v-else>The old secret stops working at once. Update every service that sends leads to use the new one. This cannot be undone.</p>
        <div class="actions">
          <Button type="button" :label="confirming === 'delete' ? 'Yes, delete secret' : 'Yes, rotate secret'" severity="danger" data-testid="webhook-confirm" @click="confirmed" />
          <Button type="button" label="Cancel" severity="secondary" data-testid="webhook-cancel" @click="confirming = null" />
        </div>
      </ModalDialog>
    </PageSection>
  </template>
</template>

<style scoped>
.shortcut-toggle { display: flex; align-items: center; gap: var(--space-2); min-height: var(--control-height); }
form { display: flex; flex-wrap: wrap; gap: var(--space-2); align-items: end; margin-bottom: var(--space-3); }
form label { flex-basis: 100%; font-size: var(--text-sm); font-weight: 500; }
form :deep(.p-inputtext) { flex: 1 1 16rem; min-width: 0; }
.shortcut-toggle input { width: 1.5rem; height: 1.5rem; }
.actions { display: flex; flex-wrap: wrap; gap: var(--space-2); margin-top: var(--space-4); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
