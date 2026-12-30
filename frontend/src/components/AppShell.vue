<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import CommandPalette from '@/components/CommandPalette.vue'
import NavIcon from '@/components/NavIcon.vue'
import ShortcutHelp from '@/components/ShortcutHelp.vue'
import TopBar from '@/components/TopBar.vue'
import UndoToast from '@/components/UndoToast.vue'
import { dealLabel } from '@/composables/useDealLabel'
import { useShortcuts } from '@/composables/useShortcuts'
import { isStep, stepLabel } from '@/steps'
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
const current = (item: NavEntry, child = false) =>
  child ? (isCurrent(item) ? 'true' : undefined) : inSection(item) || (item.status === 'planned' && isCurrent(item)) ? 'page' : undefined

type Crumb = { label: string } | { label: string; to: string }
const crumbs = computed<Crumb[]>(() => {
  const home = { label: 'Home', to: '/app' }
  if (route.name === 'home') return [{ label: 'Home' }]
  if (route.meta.section !== 'deals') return [home, { label: String(route.meta.title ?? '') }]
  const deals = route.name === 'deals' ? { label: 'Deals' } : { label: 'Deals', to: '/app/deals' }
  if (route.name === 'deals' || !String(route.name).startsWith('deal-') || route.name === 'deal-new' || route.name === 'deal-quick' || route.name === 'deal-settings') {
    return route.name === 'deals' ? [home, deals] : [home, deals, { label: String(route.meta.title ?? '') }]
  }
  const id = String(route.params.id)
  const known = dealLabel(id, evaluation)
  const dealTo = `/app/deals/${encodeURIComponent(id)}/${evaluation.id === id && evaluation.currentStep ? evaluation.currentStep : 'property'}`
  const dealCrumb = { label: known ? known.name : 'Deal', to: dealTo }
  const strategy = evaluation.id === id ? evaluation.strategy : 'ltr'
  const step = isStep(route.params.step) ? stepLabel(strategy, route.params.step) : ''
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
            :to="item.path"
            class="nav-item"
            :class="{ active: inSection(item) || isCurrent(item), parent: item.children, expanded: item.children && inSection(item) }"
            :aria-current="current(item)"
            :aria-label="linkName(item)"
          >
            <NavIcon v-if="item.icon" :name="item.icon" />
            {{ item.label }}
            <span v-if="linkName(item)" class="lead-badge" data-testid="lead-badge" aria-hidden="true">{{ badge }}</span>
            <span v-if="item.status === 'planned'" class="soon">Coming soon</span>
            <NavIcon v-if="item.children" name="chevron" class="chevron" />
          </RouterLink>
          <ul v-if="item.children && inSection(item)" class="sub sub-indent" :aria-label="`${item.label} pages`">
            <li v-for="child in item.children" :key="child.id">
              <RouterLink
                :to="child.path"
                class="nav-item sub-item"
                :class="{ active: isCurrent(child) }"
                :aria-current="current(child, true)"
              >
                <NavIcon v-if="child.icon" :name="child.icon" />
                {{ child.label }}
                <span v-if="child.status === 'planned'" class="soon">Coming soon</span>
              </RouterLink>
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
  padding: var(--space-2) var(--space-4);
  background: var(--p-primary-color);
  color: var(--p-primary-contrast-color);
  z-index: 10;
}
.skip-link:focus {
  left: 0;
}
.shell {
  display: grid;
  grid-template-columns: var(--sidebar-width) minmax(0, 1fr);
  grid-template-areas: 'top top' 'nav content';
  grid-template-rows: auto 1fr;
  min-height: 100vh;
}
.nav {
  grid-area: nav;
  background: var(--color-surface);
  border-right: var(--border);
  padding: var(--space-5) var(--space-3);
  overflow-y: auto;
}
.nav ul {
  list-style: none;
  margin: 0;
  padding: 0;
}
.nav-item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-height: var(--nav-row-height);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius);
  color: var(--p-surface-800);
  font-size: var(--text-sm);
  font-weight: 500;
  text-decoration: none;
}
a.nav-item:hover {
  background: var(--color-hover);
}
.nav-item.active {
  background: var(--p-primary-50);
  color: var(--p-primary-color);
  font-weight: 600;
}
/* An open parent keeps its tint while its children show. */
.nav-item.expanded {
  background: var(--p-primary-50);
}
.nav-item[aria-current] {
  box-shadow: inset 0 0 0 var(--border-width) var(--p-primary-color);
}
.nav-item[aria-current]:focus-visible {
  box-shadow: var(--focus-inner), inset 0 0 0 var(--border-width) var(--p-primary-color);
}
.chevron {
  margin-left: auto;
}
.expanded .chevron {
  transform: rotate(90deg);
}
@media (prefers-reduced-motion: no-preference) {
  .chevron {
    transition: transform var(--motion-slow) var(--ease);
  }
}
.lead-badge {
  display: inline-block;
  min-width: 1.4rem;
  padding: 0 var(--space-1);
  border-radius: var(--radius-pill);
  background: var(--p-primary-color);
  color: var(--p-primary-contrast-color);
  font-size: var(--text-xs);
  text-align: center;
}
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
.soon {
  margin-left: auto;
  font-size: var(--text-xs);
  font-weight: 400;
  color: var(--color-text-muted);
}
.content {
  grid-area: content;
  padding: var(--space-5) var(--space-6) var(--space-8);
  min-width: 0;
}
.content > * {
  max-width: var(--content-max-width);
}
.crumbs ol {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  list-style: none;
  margin: 0 0 var(--space-5);
  padding: 0;
  font-size: var(--text-sm);
}
.crumbs li + li::before {
  content: '/';
  margin-right: var(--space-2);
  color: var(--color-text-muted);
}
.crumbs a {
  color: var(--p-primary-color);
  text-decoration: none;
}
.crumbs a:hover {
  text-decoration: underline;
}
.nav ul.sub {
  list-style: none;
  margin: var(--space-1) 0 var(--space-2) var(--space-5);
  padding: 0 0 0 var(--space-2);
  border-left: var(--border-width) solid var(--p-surface-300);
}
.sub-item {
  min-height: var(--space-6);
  font-size: var(--text-xs);
  font-weight: 400;
}
.sub-item.active {
  background: transparent;
}
main:focus {
  outline: none;
  box-shadow: none;
}

@media (max-width: 768px) {
  .shell {
    grid-template-columns: minmax(0, 1fr);
    grid-template-areas: 'top' 'nav' 'content';
    grid-template-rows: auto auto 1fr;
  }
  .nav {
    display: none;
    border-right: 0;
    border-bottom: var(--border);
  }
  .nav.open {
    display: block;
  }
  .content {
    padding: var(--space-4);
  }
}
</style>
