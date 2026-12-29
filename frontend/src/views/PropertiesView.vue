<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import { listProperties, type Property } from '@/api/client'
import PropertyForm from '@/components/properties/PropertyForm.vue'
import DataToolbar from '@/components/ui/DataToolbar.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { matchesText } from '@/tableUtils'

const PAGE = 50
const items = ref<Property[]>([])
const total = ref(0)
const archived = ref(false)
const loading = ref(true)
const loadingMore = ref(false)
const error = ref('')
const search = ref('')
const creating = ref(false)

let seq = 0 // only the newest request may change the list, so a slow stale response cannot land in the other list

async function load(more = false) {
  const mine = ++seq
  if (more) loadingMore.value = true
  else loading.value = true
  error.value = ''
  try {
    const page = await listProperties({ archived: archived.value, offset: more ? items.value.length : 0, limit: PAGE })
    if (mine !== seq) return
    items.value = more ? [...items.value, ...page.items] : page.items
    total.value = page.total
  } catch {
    if (mine === seq) error.value = 'Could not load your properties.'
  } finally {
    if (mine === seq) {
      loading.value = false
      loadingMore.value = false
    }
  }
}

const shown = computed(() => items.value.filter((p) => matchesText(search.value, p.name, p.address, p.property_type)))

function toggleArchived() {
  archived.value = !archived.value
  creating.value = false
  void load()
}

function created(p: Property) {
  creating.value = false
  items.value = [p, ...items.value]
  total.value += 1
}

onMounted(() => load())
</script>

<template>
  <h1 tabindex="-1">Listings</h1>
  <p class="page-lede">Properties and units you manage, with their listing history. This is a record only: nothing here is published.</p>

  <Message v-if="error" severity="error" role="alert">
    {{ error }}
    <Button label="Retry" size="small" data-testid="properties-retry" @click="load()" />
  </Message>
  <p v-else-if="loading" role="status">Loading...</p>
  <template v-else>
    <DataToolbar>
      <template #search>
        <label>
          Search properties
          <InputText v-model="search" type="search" data-testid="properties-search" maxlength="100" />
        </label>
      </template>
      <template #actions>
        <Button :label="archived ? 'Show active properties' : 'Show archived properties'" severity="secondary" data-testid="archived-toggle" @click="toggleArchived" />
        <Button v-if="!archived && !creating" label="New property" data-testid="new-property" @click="creating = true" />
      </template>
    </DataToolbar>

    <PropertyForm v-if="creating" @saved="created" @cancel="creating = false" />

    <EmptyState
      v-if="items.length === 0 && !creating"
      data-testid="properties-empty"
      :title="archived ? 'No archived properties' : 'No properties yet'"
      :description="archived ? 'Archived properties appear here.' : 'Add a property, or convert a closed deal from the Deals pipeline.'"
    />
    <DataTable v-else-if="items.length" :value="shown" data-key="id" :pt="{ table: { 'aria-label': archived ? 'Archived properties' : 'Properties' } }">
      <template #empty>No properties match your search.</template>
      <Column field="name" header="Property" sortable>
        <template #body="{ data: p }">
          <RouterLink :to="{ name: 'property-detail', params: { propertyId: p.id } }">{{ p.name }}</RouterLink>
          <span class="address">{{ p.address }}</span>
        </template>
      </Column>
      <Column field="property_type" header="Type" sortable />
      <Column header="Source">
        <template #body="{ data: p }">{{ p.deal_id ? 'Converted from a deal' : 'Added by hand' }}</template>
      </Column>
    </DataTable>
    <p v-if="search && items.length < total" class="hint">Searching loaded properties only. Load more to search further.</p>
    <p v-if="items.length < total">
      <Button label="Load more" severity="secondary" data-testid="load-more" :loading="loadingMore" @click="load(true)" />
    </p>
  </template>
</template>

<style scoped>
.hint {
  color: var(--color-text-muted);
  font-size: var(--text-sm);
}
.address {
  display: block;
  color: var(--color-text-muted);
  font-size: var(--text-sm);
}
</style>
