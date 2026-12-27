<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import CommandPalette from '@/components/CommandPalette.vue'
import ShortcutHelp from '@/components/ShortcutHelp.vue'
import TopBar from '@/components/TopBar.vue'
import UndoToast from '@/components/UndoToast.vue'
import { dealLabel } from '@/composables/useDealLabel'
import { useShortcuts } from '@/composables/useShortcuts'
import { isStep, STEP_LABELS } from '@/steps'
import { useEvaluationStore } from '@/stores/evaluation'
import { useLeadNotificationsStore } from '@/stores/leadNotifications'
import { NAV, type NavEntry } from '@/workspaceNav'

const entries = NAV.filter((e) => e.status !== 'hidden')

const route = useRoute()
useShortcuts()
const leads = useLeadNotificationsStore()
const evaluation = useEvaluationStore()
onMounted(leads.start)
onBeforeUnmount(leads.stop)
const badge = computed(() => (leads.unread > 99 ? '99+' : String(leads.unread)))
// Only the Deals section link carries the unread-lead badge and its accessible name.
const linkName = (item: NavEntry) =>
  item.id === 'deals' && leads.unread > 0 ? `Deals, ${leads.unread} new ${leads.unread === 1 ? 'lead' : 'leads'}` : undefined
const menuOpen = ref(false)
watch(() => route.fullPath, () => (menuOpen.value = false))

const inSection = (item: NavEntry) => item.section !== undefined && route.meta.section === item.section
const isCurrent = (item: NavEntry) => item.routes?.includes(String(route.name)) ?? false
// The section link is the page marker; a matching sub-entry is marked "true" so only one link says "page".
const current = (item: NavEntry, child = false) => (child ? (isCurrent(item) ? 'true' : undefined) : inSection(item) ? 'page' : undefined)

type Crumb = { label: string } | { label: string; to: string }
const crumbs = computed<Crumb[]>(() => {
  const home = { label: 'Home', to: '/app' }
  if (route.name === 'home') return [{ label: 'Home' }]
  if (route.meta.section !== 'deals') return [home, { label: String(route.meta.title ?? '') }]
  const deals = route.name === 'deals' ? { label: 'Deals' } : { label: 'Deals', to: '/app/deals' }
  if (route.name === 'deals' || !String(route.name).startsWith('deal-') || route.name === 'deal-new') {
    return route.name === 'deals' ? [home, deals] : [home, deals, { label: String(route.meta.title ?? '') }]
  }
  const id = String(route.params.id)
  const known = dealLabel(id, evaluation)
  const dealTo = `/app/deals/${encodeURIComponent(id)}/${evaluation.id === id && evaluation.currentStep ? evaluation.currentStep : 'property'}`
  const dealCrumb = { label: known ? known.name : 'Deal', to: dealTo }
  const step = isStep(route.params.step) ? STEP_LABELS[route.params.step] : ''
  const section = route.name === 'deal-step' ? step || 'Evaluation' : String(route.meta.title ?? '')
  return [home, deals, dealCrumb, { label: section }]
})
</script>

<template>
  <a class="skip-link" href="#main">Skip to main content</a>
  <div class="shell">
    <TopBar :menu-open="menuOpen" @toggle-menu="menuOpen = !menuOpen" />

    <nav id="primary-nav" class="nav" :class="{ open: menuOpen }" aria-label="Primary">
      <ul>
        <li v-for="item in entries" :key="item.id">
          <RouterLink
            v-if="item.status === 'live'"
            :to="item.path"
            class="nav-item"
            :class="{ active: inSection(item) }"
            :aria-current="current(item)"
            :aria-label="linkName(item)"
          >
            {{ item.label }}
            <span v-if="linkName(item)" class="lead-badge" data-testid="lead-badge" aria-hidden="true">{{ badge }}</span>
          </RouterLink>
          <span v-else class="nav-item disabled" aria-disabled="true">
            {{ item.label }} <span class="soon">Not yet available</span>
          </span>
          <ul v-if="item.children && inSection(item)" class="sub" :aria-label="`${item.label} pages`">
            <li v-for="child in item.children" :key="child.id">
              <RouterLink
                v-if="child.status === 'live'"
                :to="child.path"
                class="nav-item sub-item"
                :class="{ active: isCurrent(child) }"
                :aria-current="current(child, true)"
              >
                {{ child.label }}
              </RouterLink>
              <span v-else class="nav-item sub-item disabled" aria-disabled="true">
                {{ child.label }} <span class="soon">Not yet available</span>
              </span>
            </li>
          </ul>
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
      <div v-if="$slots['page-header']" class="page-header-slot">
        <slot name="page-header" />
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
.sub {
  list-style: none;
  margin: 0.25rem 0 0.5rem 0.75rem;
  padding: 0;
}
.sub-item {
  font-size: 0.9375rem;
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
