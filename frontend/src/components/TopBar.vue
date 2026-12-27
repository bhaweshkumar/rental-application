<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import Menu from 'primevue/menu'

import { helpOpen, paletteOpen } from '@/composables/useShortcuts'
import { useLeadNotificationsStore } from '@/stores/leadNotifications'
import { LEADS_PATH, NAV, NEW_MENU } from '@/workspaceNav'

defineProps<{ menuOpen: boolean }>()
defineEmits<{ toggleMenu: [] }>()

const router = useRouter()
const leads = useLeadNotificationsStore()
const newMenu = ref<InstanceType<typeof Menu> | null>(null)
const accountMenu = ref<InstanceType<typeof Menu> | null>(null)
const newOpen = ref(false)
const accountOpen = ref(false)

const newItems = NEW_MENU.map((e) => ({ label: e.label, command: () => void router.push(e.path) }))
const settings = NAV.find((e) => e.id === 'settings')!
const accountItems = [
  { label: settings.label, command: () => void router.push(settings.path) },
  { label: 'Keyboard shortcuts', command: () => (helpOpen.value = true) },
]
const bellName = () =>
  leads.unread > 0 ? `Notifications, ${leads.unread} new ${leads.unread === 1 ? 'lead' : 'leads'}` : 'Notifications, no new leads'
const badge = () => (leads.unread > 99 ? '99+' : String(leads.unread))
</script>

<template>
  <header class="topbar">
    <button type="button" class="menu-button" aria-controls="primary-nav" :aria-expanded="menuOpen" @click="$emit('toggleMenu')">Menu</button>
    <span class="brand">Rental Evaluation</span>
    <button type="button" class="tb-btn search" data-testid="topbar-search" @click="paletteOpen = true">Search or jump…</button>
    <span class="spacer" />
    <button
      type="button"
      class="tb-btn"
      aria-haspopup="menu"
      aria-controls="new-menu"
      :aria-expanded="newOpen"
      data-testid="topbar-new"
      @click="newMenu?.toggle($event)"
    >
      + New
    </button>
    <Menu id="new-menu" ref="newMenu" :model="newItems" popup @show="newOpen = true" @hide="newOpen = false" />
    <RouterLink :to="LEADS_PATH" class="tb-btn bell" :aria-label="bellName()" data-testid="topbar-bell">
      Notifications
      <span v-if="leads.unread > 0" class="bell-badge" data-testid="bell-badge" aria-hidden="true">{{ badge() }}</span>
    </RouterLink>
    <button
      type="button"
      class="tb-btn"
      aria-haspopup="menu"
      aria-controls="account-menu"
      :aria-expanded="accountOpen"
      data-testid="topbar-account"
      @click="accountMenu?.toggle($event)"
    >
      Account
    </button>
    <Menu id="account-menu" ref="accountMenu" :model="accountItems" popup @show="accountOpen = true" @hide="accountOpen = false" />
  </header>
</template>

<style scoped>
.topbar {
  grid-area: top;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.5rem 1rem;
  background: var(--p-surface-0);
  border-bottom: 1px solid var(--p-surface-200);
}
.brand {
  font-weight: 600;
  color: var(--p-primary-color);
}
.spacer {
  flex: 1;
}
.menu-button {
  display: none;
}
.tb-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  min-height: 2.25rem;
  padding: 0 0.75rem;
  border: 1px solid var(--p-surface-300);
  border-radius: 6px;
  background: var(--p-surface-0);
  color: var(--p-surface-800);
  font: inherit;
  text-decoration: none;
  cursor: pointer;
}
.tb-btn:hover {
  background: var(--p-surface-100);
}
.search {
  min-width: 14rem;
  color: var(--p-surface-700);
  justify-content: flex-start;
}
.bell-badge {
  min-width: 1.4rem;
  padding: 0 0.4rem;
  border-radius: 999px;
  background: var(--p-primary-color);
  color: var(--p-primary-contrast-color);
  font-size: 0.75rem;
  text-align: center;
}

@media (max-width: 768px) {
  .menu-button {
    display: block;
    min-height: 2.75rem;
    padding: 0 1rem;
    border: 1px solid var(--p-surface-300);
    border-radius: 6px;
    background: var(--p-surface-0);
    color: inherit;
    font: inherit;
  }
  .search {
    min-width: 0;
  }
}
</style>
