<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'

import { ApiError, archiveProperty, archiveUnit, getProperty, restoreProperty, type Property, type Unit, type UnitStatus } from '@/api/client'
import PropertyForm from '@/components/properties/PropertyForm.vue'
import UnitForm from '@/components/properties/UnitForm.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageSection from '@/components/ui/PageSection.vue'
import { formatCurrency } from '@/format'

const route = useRoute()
const id = computed(() => String(route.params.propertyId))
const prop = ref<(Property & { units: Unit[] }) | null>(null)
const loading = ref(true)
const error = ref('')
const notFound = ref(false)
const actionError = ref('')
const blocked = ref('')
const editing = ref(false)
const addingUnit = ref(false)

const STATUS_LABELS: Record<UnitStatus, string> = { vacant: 'Vacant', listed: 'Listed', leased: 'Leased', offline: 'Offline' }
const STATUS_CHIP: Record<UnitStatus, string> = { vacant: 'chip-warning', listed: 'chip-success', leased: 'chip-info', offline: '' }

async function load() {
  loading.value = true
  error.value = ''
  notFound.value = false
  try {
    prop.value = await getProperty(id.value)
  } catch (e) {
    prop.value = null
    if (e instanceof ApiError && e.status === 404) notFound.value = true
    error.value = e instanceof ApiError && e.status === 404 ? 'This property was not found.' : 'Could not load this property.'
  } finally {
    loading.value = false
  }
}

// D10: archiving is blocked while a unit has an active listing; name the units and say what to do.
function blockedMessage(e: unknown): string | null {
  if (!(e instanceof ApiError) || e.status !== 409) return null
  const detail = e.detail.find((d) => d.code === 'ACTIVE_LISTING') as ({ unit_ids?: string[] } & typeof e.detail[number]) | undefined
  if (!detail) return null
  const labels = (detail.unit_ids ?? []).map((u) => prop.value?.units.find((x) => x.id === u)?.label ?? 'a unit')
  return `${labels.join(', ')} ${labels.length === 1 ? 'has' : 'have'} an active listing. End the listing first, then archive.`
}

async function archive() {
  actionError.value = blocked.value = ''
  try {
    const row = await archiveProperty(id.value)
    if (prop.value) prop.value = { ...prop.value, ...row, units: prop.value.units }
  } catch (e) {
    blocked.value = blockedMessage(e) ?? ''
    if (!blocked.value) actionError.value = 'Could not archive this property.'
  }
}

async function restore() {
  actionError.value = blocked.value = ''
  try {
    const row = await restoreProperty(id.value)
    if (prop.value) prop.value = { ...prop.value, ...row, units: prop.value.units }
  } catch {
    actionError.value = 'Could not restore this property.'
  }
}

async function archiveOne(u: Unit) {
  actionError.value = blocked.value = ''
  try {
    await archiveUnit(u.id)
    if (prop.value) prop.value = { ...prop.value, units: prop.value.units.filter((x) => x.id !== u.id) }
  } catch (e) {
    blocked.value = blockedMessage(e) ?? ''
    if (!blocked.value) actionError.value = `Could not archive ${u.label}.`
  }
}

function saved(row: Property) {
  editing.value = false
  if (prop.value) prop.value = { ...prop.value, ...row, units: prop.value.units }
}

function unitSaved(u: Unit) {
  addingUnit.value = false
  if (prop.value) prop.value = { ...prop.value, units: [...prop.value.units, u] }
}

onMounted(load)
watch(id, load)
</script>

<template>
  <p><RouterLink :to="{ name: 'module-listings' }">All properties</RouterLink></p>
  <Message v-if="error" severity="error" role="alert">
    {{ error }}
    <Button v-if="!notFound" label="Retry" size="small" data-testid="property-retry" @click="load" />
  </Message>
  <p v-else-if="loading" role="status">Loading...</p>
  <template v-else-if="prop">
    <h1 tabindex="-1">{{ prop.name }}</h1>
    <p class="page-lede">{{ prop.address }}<template v-if="prop.property_type"> · {{ prop.property_type }}</template></p>
    <Message v-if="prop.archived" severity="info" data-testid="archived-banner">This property is archived. Restore it to add units or listings.</Message>
    <Message v-if="actionError" severity="error" role="alert">{{ actionError }}</Message>
    <Message v-if="blocked" severity="warn" role="alert" data-testid="archive-blocked">{{ blocked }}</Message>

    <div class="top-actions">
      <Button v-if="!prop.archived && !editing" label="Edit property" severity="secondary" data-testid="property-edit" @click="editing = true" />
      <Button v-if="!prop.archived" label="Archive property" severity="secondary" data-testid="property-archive" @click="archive" />
      <Button v-else label="Restore property" data-testid="property-restore" @click="restore" />
    </div>
    <PropertyForm v-if="editing" :initial="prop" @saved="saved" @cancel="editing = false" />

    <PageSection id="units" title="Units">
      <p v-if="!prop.archived && !addingUnit">
        <Button label="Add unit" data-testid="add-unit" @click="addingUnit = true" />
      </p>
      <UnitForm v-if="addingUnit" :property-id="prop.id" @saved="unitSaved" @cancel="addingUnit = false" />
      <EmptyState v-if="prop.units.length === 0" data-testid="units-empty" title="No units yet" description="Add a unit to start recording listings." />
      <DataTable v-else :value="prop.units" data-key="id" :pt="{ table: { 'aria-label': 'Units' } }">
        <Column field="label" header="Unit">
          <template #body="{ data: u }">
            <RouterLink :to="{ name: 'unit-detail', params: { propertyId: prop.id, unitId: u.id } }">{{ u.label }}</RouterLink>
          </template>
        </Column>
        <Column header="Beds / baths">
          <template #body="{ data: u }">{{ u.beds ?? '–' }} / {{ u.baths ?? '–' }}</template>
        </Column>
        <Column header="Sq ft">
          <template #body="{ data: u }">{{ u.sq_ft ?? '–' }}</template>
        </Column>
        <Column header="Target rent">
          <template #body="{ data: u }">{{ u.target_rent === null ? '–' : formatCurrency(u.target_rent) }}</template>
        </Column>
        <Column header="Status">
          <template #body="{ data: u }">
            <span class="chip" :class="STATUS_CHIP[u.status as UnitStatus]" :data-testid="`unit-status-${u.id}`">{{ STATUS_LABELS[u.status as UnitStatus] }}</span>
          </template>
        </Column>
        <Column v-if="!prop.archived" header="Actions">
          <template #body="{ data: u }">
            <Button label="Archive" size="small" severity="secondary" :aria-label="`Archive ${u.label}`" @click="archiveOne(u)" />
          </template>
        </Column>
      </DataTable>
    </PageSection>
  </template>
</template>
