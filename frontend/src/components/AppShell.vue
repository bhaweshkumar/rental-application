<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import CommandPalette from '@/components/CommandPalette.vue'
import ShortcutHelp from '@/components/ShortcutHelp.vue'
import UndoToast from '@/components/UndoToast.vue'
import { useShortcuts } from '@/composables/useShortcuts'
import { isStep, STEP_LABELS } from '@/steps'
import { useLeadNotificationsStore } from '@/stores/leadNotifications'

type Section = 'home' | 'evaluate' | 'properties' | 'settings'

const LIVE: { label: string; to: string; section: Section; name?: string }[] = [
  { label: 'Home', to: '/', section: 'home' },
  { label: 'Evaluate Property', to: '/evaluate/new', section: 'evaluate' },
  { label: 'My Properties', to: '/properties', section: 'properties' },
  { label: 'Compare', to: '/compare', section: 'properties', name: 'compare' },
  { label: 'Settings', to: '/settings', section: 'settings' },
]
const SOON = [ 'Portfolio', 'Market Research', 'Reports']

const route = useRoute()
useShortcuts()
const leads = useLeadNotificationsStore()
onMounted(leads.start)
onBeforeUnmount(leads.stop)
const badge = computed(() => (leads.unread > 99 ? '99+' : String(leads.unread)))
const linkName = (item: { section: Section; name?: string }) =>
  item.section === 'properties' && !item.name && leads.unread > 0
    ? `My Properties, ${leads.unread} new ${leads.unread === 1 ? 'lead' : 'leads'}`
    : undefined
const menuOpen = ref(false)
watch(() => route.fullPath, () => (menuOpen.value = false))

// Compare shares the properties section but is its own nav item.
const isActive = (item: { section: Section; name?: string }) =>
  route.meta.section === item.section && (route.name === 'compare') === (item.name === 'compare')

const crumbs = computed(() => {
  const home = { label: 'Home', to: '/' }
  const section = LIVE.find(isActive)
  if (route.meta.section === 'home') return [{ label: 'Home' }]
  if (route.name === 'evaluation') {
    const step = isStep(route.params.step) ? STEP_LABELS[route.params.step] : ''
    return [home, { label: 'My Properties', to: '/properties' }, { label: step ? `Evaluation: ${step}` : 'Evaluation' }]
  }
  return [home, { label: section?.label ?? String(route.meta.title ?? '') }]
})
</script>

<template>
  <a class="skip-link" href="#main">Skip to main content</a>
  <div class="shell">
    <header class="topbar">
      <button
        type="button"
        class="menu-button"
        aria-controls="primary-nav"
        :aria-expanded="menuOpen"
        @click="menuOpen = !menuOpen"
      >
        Menu
      </button>
      <span class="brand">Rental Evaluation</span>
    </header>

    <nav id="primary-nav" class="nav" :class="{ open: menuOpen }" aria-label="Primary">
      <ul>
        <li v-for="item in LIVE" :key="item.to">
          <RouterLink
            :to="item.to"
            class="nav-item"
            :class="{ active: isActive(item) }"
            :aria-current="isActive(item) ? 'page' : undefined"
            :aria-label="linkName(item)"
          >
            {{ item.label }}
            <span v-if="linkName(item)" class="lead-badge" data-testid="lead-badge" aria-hidden="true">{{ badge }}</span>
          </RouterLink>
        </li>
        <li v-for="label in SOON" :key="label">
          <span class="nav-item disabled" aria-disabled="true">
            {{ label }} <span class="soon">Not yet available</span>
          </span>
        </li>
      </ul>
    </nav>

    <p class="sr-only" role="status" aria-live="polite" data-testid="lead-announcement">{{ leads.announcement }}</p>

    <div class="content">
      <nav class="crumbs" aria-label="Breadcrumb">
        <ol>
          <li v-for="(crumb, i) in crumbs" :key="i">
            <RouterLink v-if="'to' in crumb" :to="crumb.to">{{ crumb.label }}</RouterLink>
            <span v-else aria-current="page">{{ crumb.label }}</span>
          </li>
        </ol>
      </nav>
      <div v-if="$slots['evaluation-header']" class="evaluation-header">
        <slot name="evaluation-header" />
      </div>
      <main id="main" tabindex="-1">
        <slot />
      </main>
    </div>
    <UndoToast />
    <CommandPalette />
    <ShortcutHelp />
  </div>
</template>

<style scoped>
.skip-link {
  position: absolute;
  left: -999px;
  top: 0;
  padding: 0.5rem 1rem;
  background: var(--p-primary-color);
  color: var(--p-primary-contrast-color);
  z-index: 10;
}
.skip-link:focus {
  left: 0;
}
.shell {
  display: grid;
  grid-template-columns: 16rem 1fr;
  grid-template-areas: 'top top' 'nav content';
  grid-template-rows: auto 1fr;
  min-height: 100vh;
}
.topbar {
  grid-area: top;
  display: flex;
  align-items: center;
  gap: 1rem;
  padding: 0.5rem 1rem;
  background: var(--p-surface-0);
  border-bottom: 1px solid var(--p-surface-200);
}
.menu-button {
  display: none;
}
.brand {
  font-weight: 600;
  color: var(--p-primary-color);
}
.nav {
  grid-area: nav;
  background: var(--p-surface-0);
  border-right: 1px solid var(--p-surface-200);
  padding: 1.5rem 0.75rem;
}
.nav ul {
  list-style: none;
  margin: 0;
  padding: 0;
}
.nav-item {
  display: block;
  padding: 0.5rem 0.75rem;
  border-radius: 6px;
  color: var(--p-surface-800);
  text-decoration: none;
}
a.nav-item:hover {
  background: var(--p-surface-100);
}
.nav-item.active {
  background: var(--p-primary-50);
  color: var(--p-primary-color);
  font-weight: 600;
  box-shadow: inset 0 0 0 1px var(--p-primary-color);
}
.nav-item.disabled {
  color: var(--p-surface-600);
  cursor: not-allowed;
}
.lead-badge {
  display: inline-block;
  min-width: 1.4rem;
  margin-left: 0.5rem;
  padding: 0 0.4rem;
  border-radius: 999px;
  background: var(--p-primary-color);
  color: var(--p-primary-contrast-color);
  font-size: 0.75rem;
  text-align: center;
}
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
.soon {
  display: block;
  font-size: 0.75rem;
}
.content {
  grid-area: content;
  padding: 1rem 2rem 2rem;
  min-width: 0;
}
.crumbs ol {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  list-style: none;
  margin: 0 0 1rem;
  padding: 0;
  font-size: 0.875rem;
}
.crumbs li + li::before {
  content: '/';
  margin-right: 0.5rem;
  color: var(--p-surface-500);
}
.crumbs a {
  color: var(--p-primary-color);
}
.evaluation-header {
  margin-bottom: 1rem;
  padding-bottom: 0.75rem;
  border-bottom: 1px solid var(--p-surface-200);
}
main:focus {
  outline: none;
}

@media (max-width: 768px) {
  .shell {
    grid-template-columns: 1fr;
    grid-template-areas: 'top' 'nav' 'content';
    grid-template-rows: auto auto 1fr;
  }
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
  .nav {
    display: none;
    border-right: 0;
    border-bottom: 1px solid var(--p-surface-200);
  }
  .nav.open {
    display: block;
  }
  .content {
    padding: 1rem;
  }
}
</style>
