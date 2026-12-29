<script setup lang="ts">
import { computed, nextTick, onMounted, ref, useTemplateRef, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import { ApiError, endListing, getProperty, listUnitListings, setUnitStatus, updateListing, type Listing, type ListingEndReason, type Property, type Unit, type UnitStatus } from '@/api/client'
import EndListingDialog from '@/components/properties/EndListingDialog.vue'
import ListingForm from '@/components/properties/ListingForm.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageSection from '@/components/ui/PageSection.vue'
import { formatCurrency } from '@/format'

const route = useRoute()
const propertyId = computed(() => String(route.params.propertyId))
const unitId = computed(() => String(route.params.unitId))

const property = ref<Property | null>(null)
const unit = ref<Unit | null>(null)
const listings = ref<Listing[]>([])
const loading = ref(true)
const error = ref('')
const notFound = ref(false)
const actionError = ref('')
const creating = ref(false)
const ending = ref(false)
const endBusy = ref(false)
const changingRent = ref(false)
const rentValue = ref('')
const rentError = ref('')
const busy = ref(false)
const title = useTemplateRef<HTMLElement>('title')
const focusTitle = () => nextTick(() => title.value?.focus())
const propertyArchived = computed(() => !!property.value?.archived)

const STATUS_LABELS: Record<UnitStatus, string> = { vacant: 'Vacant', listed: 'Listed', leased: 'Leased', offline: 'Offline' }
const STATUS_CHIP: Record<UnitStatus, string> = { vacant: 'chip-warning', listed: 'chip-success', leased: 'chip-info', offline: '' }
const REASON_LABELS: Record<ListingEndReason, string> = { rented: 'Rented', withdrawn: 'Withdrawn', expired: 'Expired' }

const active = computed(() => listings.value.find((l) => l.status === 'active') ?? null)
const canList = computed(() => unit.value?.status === 'vacant' && !unit.value.archived && !active.value && !propertyArchived.value)

async function loadListings() {
  listings.value = (await listUnitListings(unitId.value)).items
}

// Reload listings after a successful write; a failure here must not be reported as a failed write.
async function refreshListings() {
  try {
    await loadListings()
  } catch {
    await load()
  }
}

async function load() {
  loading.value = true
  error.value = ''
  notFound.value = false
  creating.value = ending.value = changingRent.value = false
  actionError.value = ''
  try {
    const p = await getProperty(propertyId.value)
    property.value = p
    unit.value = p.units.find((u) => u.id === unitId.value) ?? null
    if (!unit.value) {
      notFound.value = true
      error.value = 'This unit was not found.'
      return
    }
    await loadListings()
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) {
      notFound.value = true
      error.value = 'This unit was not found.'
    } else {
      error.value = 'Could not load this unit.'
    }
  } finally {
    loading.value = false
  }
}

const setStatus = (status: UnitStatus) => {
  if (unit.value) unit.value = { ...unit.value, status }
}

async function listingCreated() {
  creating.value = false
  setStatus('listed')
  void focusTitle()
  await refreshListings()
}

async function listingConflict() {
  creating.value = false
  await load()
}

async function confirmEnd(reason: ListingEndReason) {
  if (!active.value || endBusy.value) return
  endBusy.value = true
  actionError.value = ''
  try {
    await endListing(active.value.id, reason)
    setStatus(reason === 'rented' ? 'leased' : 'vacant')
    ending.value = false
    void focusTitle()
    await refreshListings()
  } catch (e) {
    ending.value = false
    const msg = e instanceof ApiError && e.status === 409 ? 'This listing has already ended. The page was refreshed.' : 'Could not end the listing.'
    await load()
    actionError.value = msg
  } finally {
    endBusy.value = false
  }
}

function startRentChange() {
  rentValue.value = String(active.value?.asking_rent ?? '')
  rentError.value = ''
  changingRent.value = true
}

async function saveRent() {
  const n = rentValue.value.trim() === '' ? NaN : Number(rentValue.value)
  if (!Number.isFinite(n) || n <= 0) {
    rentError.value = 'Asking rent must be greater than zero.'
    return
  }
  if (busy.value || !active.value) return
  busy.value = true
  rentError.value = ''
  actionError.value = ''
  try {
    await updateListing(active.value.id, { asking_rent: n })
    changingRent.value = false
    void focusTitle()
  } catch {
    actionError.value = 'Could not change the asking rent.'
    busy.value = false
    return
  }
  busy.value = false
  await refreshListings()
}

async function changeStatus(status: UnitStatus) {
  if (busy.value) return
  busy.value = true
  actionError.value = ''
  try {
    unit.value = await setUnitStatus(unitId.value, status)
  } catch {
    actionError.value = 'Could not change the unit status.'
  } finally {
    busy.value = false
  }
}

onMounted(load)
watch([propertyId, unitId], load)
</script>

<template>
  <p>
    <RouterLink :to="{ name: 'property-detail', params: { propertyId } }">{{ property?.name ?? 'Back to property' }}</RouterLink>
  </p>
  <h1 ref="title" tabindex="-1">{{ unit?.label ?? 'Unit' }}</h1>
  <Message v-if="error" severity="error" role="alert">
    {{ error }}
    <Button v-if="!notFound" label="Retry" size="small" data-testid="unit-retry" @click="load" />
  </Message>
  <p v-else-if="loading" role="status">Loading...</p>
  <template v-else-if="unit">
    <p class="page-lede">
      <span class="chip" :class="STATUS_CHIP[unit.status]" data-testid="unit-status">{{ STATUS_LABELS[unit.status] }}</span>
      <template v-if="unit.target_rent !== null"> Target rent {{ formatCurrency(unit.target_rent) }} per month.</template>
    </p>
    <Message v-if="propertyArchived" severity="warn" data-testid="archived-banner">This property is archived. Restore it to list or change this unit.</Message>
    <Message v-if="actionError" severity="error" role="alert">{{ actionError }}</Message>

    <div class="top-actions">
      <Button v-if="canList && !creating" label="New listing" data-testid="new-listing" @click="creating = true" />
      <Button v-if="unit.status === 'vacant' && !active && !propertyArchived" label="Take offline" severity="secondary" data-testid="unit-offline" :disabled="busy" @click="changeStatus('offline')" />
      <Button v-if="(unit.status === 'offline' || unit.status === 'leased') && !propertyArchived" label="Mark vacant" severity="secondary" data-testid="unit-vacant" :disabled="busy" @click="changeStatus('vacant')" />
    </div>
    <ListingForm v-if="creating" :unit-id="unit.id" @saved="listingCreated" @conflict="listingConflict" @cancel="creating = false" />

    <PageSection v-if="active" id="active" title="Active listing">
      <div data-testid="active-listing">
        <p>
          <strong>{{ formatCurrency(active.asking_rent) }}</strong> per month, available {{ active.available_on }}.
          {{ active.days_on_market }} {{ active.days_on_market === 1 ? 'day' : 'days' }} on the market.
        </p>
        <p v-if="active.channels.length">Posted on {{ active.channels.join(', ') }}.</p>
        <p v-if="active.description">{{ active.description }}</p>
        <form v-if="changingRent" class="rate-edit" data-testid="rent-form" @submit.prevent="saveRent">
          <label for="rent-input">New asking rent per month, USD</label>
          <InputText id="rent-input" v-model="rentValue" data-testid="rent-input" inputmode="decimal" :invalid="!!rentError" :aria-invalid="!!rentError" :aria-describedby="rentError ? 'rent-err' : undefined" />
          <Button type="submit" label="Save rent" size="small" data-testid="rent-save" :disabled="busy" />
          <Button label="Cancel" size="small" severity="secondary" @click="changingRent = false" />
          <small v-if="rentError" id="rent-err" role="alert">{{ rentError }}</small>
        </form>
        <div class="top-actions">
          <Button v-if="!changingRent" label="Change rent" severity="secondary" data-testid="change-rent" @click="startRentChange" />
          <Button label="End listing" severity="secondary" data-testid="end-listing" @click="ending = true" />
        </div>
      </div>
    </PageSection>

    <PageSection id="history" title="Listing history">
      <EmptyState v-if="listings.length === 0" data-testid="history-empty" title="No listings yet" description="Create a listing to start recording asking rent and days on market." />
      <DataTable v-else :value="listings" data-key="id" data-testid="listing-history" :pt="{ table: { 'aria-label': 'Listing history' } }">
        <Column header="Started" field="started_on" />
        <Column header="Asking rent">
          <template #body="{ data: l }">
            {{ formatCurrency(l.asking_rent) }}
            <span v-if="l.rent_changes.length > 1" class="muted"> (changed {{ l.rent_changes.length - 1 }} {{ l.rent_changes.length === 2 ? 'time' : 'times' }})</span>
          </template>
        </Column>
        <Column header="Days on market" field="days_on_market" />
        <Column header="Outcome">
          <template #body="{ data: l }">{{ l.status === 'active' ? 'Active' : `${REASON_LABELS[l.end_reason as ListingEndReason]} on ${l.ended_on}` }}</template>
        </Column>
      </DataTable>
    </PageSection>
    <EndListingDialog :open="ending" :busy="endBusy" @confirm="confirmEnd" @close="ending = false" />
  </template>
</template>

<style scoped>
.rate-edit {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  margin-bottom: var(--space-3);
}
.rate-edit label {
  flex-basis: 100%;
  font-size: var(--text-sm);
  font-weight: 500;
}
.rate-edit small {
  flex-basis: 100%;
  color: var(--status-danger-text);
  font-weight: 600;
}
.muted {
  color: var(--color-text-muted);
  font-size: var(--text-sm);
}
</style>
