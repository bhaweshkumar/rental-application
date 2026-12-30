<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import CommandPalette from '@/components/CommandPalette.vue'
import NavIcon from '@/components/NavIcon.vue'
import ShortcutHelp from '@/components/ShortcutHelp.vue'
import TopBar from '@/components/TopBar.vue'
import UndoToast from '@/components/UndoToast.vue'
import { dealLabel } from '@/composables/useDealLabel'
import { collapsed, isOpen, openSection, toggleSection, toggleSidebar } from '@/composables/useNavState'
import { useShortcuts } from '@/composables/useShortcuts'
import { isStep, stepLabel } from '@/steps'
import { useEvaluationStore } from '@/stores/evaluation'
import { useLeadNotificationsStore } from '@/stores/leadNotifications'
import { NAV, type NavEntry } from '@/workspaceNav'

const entries = NAV.filter((e) => e.status !== 'hidden')
const GROUPS = [
  { id: 'workspace', label: 'Workspace' },
  { id: 'modules', label: 'Modules' },
  { id: 'account', label: 'Account' },
] as const
const groups = GROUPS.map((g) => ({ ...g, items: entries.filter((e) => e.group === g.id) })).filter((g) => g.items.length > 0)

// The rail is a desktop layout; the mobile drawer always shows the full menu.
const mobile = ref(window.matchMedia?.('(max-width: 768px)').matches ?? false)
const rail = computed(() => collapsed.value && !mobile.value)
const tipOff = ref(false)
const navEl = ref<HTMLElement | null>(null)
// A focused nav control can vanish when the rail collapses; keep keyboard users in the nav.
watch(
  rail,
  async () => {
    const had = navEl.value?.contains(document.activeElement) ?? false
    await nextTick()
    if (had && !navEl.value?.contains(document.activeElement)) navEl.value?.querySelector<HTMLElement>('.rail-toggle')?.focus()
  },
  { flush: 'pre' },
)
// Escape dismisses rail tooltips wherever focus is (WCAG 1.4.13), including hover-only ones.
const onDocKey = (e: KeyboardEvent) => e.key === 'Escape' && (tipOff.value = true)
let mq: MediaQueryList | undefined
const NAV_KEYS = ['ArrowDown', 'ArrowUp', 'Home', 'End']
// Arrows, Home and End move focus between the visible nav controls.
function onNavKey(e: KeyboardEvent) {
  if (!NAV_KEYS.includes(e.key)) return
  const items = [...(e.currentTarget as HTMLElement).querySelectorAll<HTMLElement>('a.nav-item, button')]
  const i = items.indexOf(e.target as HTMLElement)
  if (i < 0) return
  const next = e.key === 'Home' ? 0 : e.key === 'End' ? items.length - 1 : e.key === 'ArrowDown' ? Math.min(i + 1, items.length - 1) : Math.max(i - 1, 0)
  e.preventDefault()
  items[next]?.focus()
}
const syncMobile = () => (mobile.value = mq?.matches ?? false)

const route = useRoute()
useShortcuts()
const leads = useLeadNotificationsStore()
const evaluation = useEvaluationStore()
onMounted(() => {
  leads.start()
  mq = window.matchMedia?.('(max-width: 768px)')
  syncMobile()
  mq?.addEventListener('change', syncMobile)
  document.addEventListener('keydown', onDocKey)
})
onBeforeUnmount(() => {
  leads.stop()
  mq?.removeEventListener('change', syncMobile)
  document.removeEventListener('keydown', onDocKey)
})
const badge = computed(() => (leads.unread > 99 ? '99+' : String(leads.unread)))
// Only the Deals section link carries the unread-lead badge and its accessible name.
const linkName = (item: NavEntry) =>
  item.id === 'deals' && leads.unread > 0 ? `Deals, ${leads.unread} new ${leads.unread === 1 ? 'lead' : 'leads'}` : undefined
const menuOpen = ref(false)
watch(() => route.fullPath, () => (menuOpen.value = false))
// Entering a section from elsewhere reopens it; moving inside a closed section, or the first load of a page, leaves it closed.
let loaded = route.matched.length > 0
let seenSection = route.meta.section
watch(
  () => route.fullPath,
  () => {
    const now = route.meta.section
    const parent = entries.find((e) => e.children && now && e.section === now)
    if (loaded && parent && now !== seenSection) openSection(parent.id)
    seenSection = now
    loaded = loaded || route.matched.length > 0
  },
)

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
  <div class="shell" :class="{ rail }">
    <TopBar :menu-open="menuOpen" @toggle-menu="menuOpen = !menuOpen" />

    <nav
      id="primary-nav"
      class="nav"
      :class="{ open: menuOpen, 'tip-dismissed': tipOff }"
      ref="navEl"
      aria-label="Primary"
      @keydown="onNavKey"
      @mouseleave="tipOff = false"
      @focusin="tipOff = false"
    >
      <button
        type="button"
        class="rail-toggle"
        data-testid="sidebar-toggle"
        :aria-label="rail ? 'Expand sidebar' : 'Collapse sidebar'"
        :aria-expanded="!rail"
        aria-controls="primary-nav"
        :data-tip="rail ? 'Expand sidebar' : undefined"
        @click="toggleSidebar"
      >
        <NavIcon name="panel" class="panel-icon" />
        <span class="toggle-text" aria-hidden="true">Collapse</span>
      </button>
      <template v-for="g in groups" :key="g.id">
        <p :id="`nav-group-${g.id}`" class="nav-group">{{ g.label }}</p>
        <ul :aria-labelledby="`nav-group-${g.id}`">
          <li v-for="item in g.items" :key="item.id">
            <div class="nav-row">
              <RouterLink
                :to="item.path"
                class="nav-item"
                :class="{ active: inSection(item) || isCurrent(item), parent: item.children, expanded: item.children && isOpen(item.id) }"
                :aria-current="current(item)"
                :aria-label="linkName(item)"
                :data-tip="rail ? item.label : undefined"
              >
                <NavIcon v-if="item.icon" :name="item.icon" />
                <span class="label">{{ item.label }}</span>
                <span v-if="linkName(item)" class="lead-badge" data-testid="lead-badge" aria-hidden="true">{{ badge }}</span>
                <span v-if="item.status === 'planned'" class="soon"> Coming soon</span>
              </RouterLink>
              <button
                v-if="item.children && !rail"
                type="button"
                class="section-toggle"
                :class="{ open: isOpen(item.id) }"
                :aria-label="`${item.label} pages`"
                :aria-expanded="isOpen(item.id)"
                :aria-controls="isOpen(item.id) ? `nav-sub-${item.id}` : undefined"
                @click="toggleSection(item.id)"
              >
                <NavIcon name="chevron" class="chevron" />
              </button>
            </div>
            <ul v-if="item.children && !rail && isOpen(item.id)" :id="`nav-sub-${item.id}`" class="sub sub-indent" :aria-label="`${item.label} pages`">
              <li v-for="child in item.children" :key="child.id">
                <RouterLink
                  :to="child.path"
                  class="nav-item sub-item"
                  :class="{ active: isCurrent(child) }"
                  :aria-current="current(child, true)"
                >
                  <NavIcon v-if="child.icon" :name="child.icon" />
                  <span class="label">{{ child.label }}</span>
                  <span v-if="child.status === 'planned'" class="soon"> Coming soon</span>
                </RouterLink>
              </li>
            </ul>
          </li>
        </ul>
      </template>
    </nav>

    <p class="sr-only" role="status" aria-live="polite" data-testid="lead-announcement">{{ leads.announcement }}</p>

    <div class="content">
      <nav class="crumbs" aria-label="Breadcrumb">
        <ol>
          <li v-for="(crumb, i) in crumbs" :key="i">
            <NavIcon v-if="i > 0" name="chevron" class="crumb-sep" />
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
.nav-item[aria-current] {
  box-shadow: inset 0 0 0 var(--border-width) var(--p-primary-color);
}
.nav-item[aria-current]:focus-visible {
  box-shadow: var(--focus-inner), inset 0 0 0 var(--border-width) var(--p-primary-color);
}
.nav-row {
  display: flex;
  align-items: center;
  gap: var(--space-1);
}
.nav-row > .nav-item {
  flex: 1;
  min-width: 0;
}
.section-toggle,
.rail-toggle {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 0;
  border-radius: var(--radius);
  background: transparent;
  color: var(--p-surface-800);
  cursor: pointer;
}
.section-toggle {
  width: var(--nav-row-height);
  height: var(--nav-row-height);
}
.section-toggle:hover,
.rail-toggle:hover {
  background: var(--color-hover);
}
.section-toggle.open .chevron {
  transform: rotate(90deg);
}
.rail-toggle {
  gap: var(--space-2);
  width: 100%;
  min-height: var(--nav-row-height);
  padding: var(--space-2) var(--space-3);
  margin-bottom: var(--space-3);
  font: inherit;
  font-size: var(--text-sm);
}
.nav-group {
  margin: var(--space-4) 0 var(--space-1);
  padding: 0 var(--space-3);
  font-size: var(--text-xs);
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--color-text-muted);
}
.rail-toggle + .nav-group {
  margin-top: 0;
}
.nav-item {
  position: relative;
}
.nav-item.active:not(.sub-item)::before {
  content: '';
  position: absolute;
  left: 0;
  top: var(--space-2);
  bottom: var(--space-2);
  width: var(--space-1);
  border-radius: var(--radius-pill);
  background: var(--p-primary-color);
}
@media (prefers-reduced-motion: no-preference) {
  .chevron,
  .panel-icon {
    transition: transform var(--motion-slow) var(--ease);
  }
  .shell {
    transition: grid-template-columns var(--motion-slow) var(--ease);
  }
}

/* Collapsed rail (REQ-1102): icons only; labels stay in the accessibility tree. */
.shell.rail {
  grid-template-columns: var(--sidebar-rail-width) minmax(0, 1fr);
}
.rail .nav {
  padding-inline: var(--space-2);
  overflow: visible;
}
.rail .label,
.rail .toggle-text,
.rail .soon {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}
.rail .nav-group {
  display: none;
}
.rail .nav ul ~ ul {
  margin-top: var(--space-2);
  padding-top: var(--space-2);
  border-top: var(--border);
}
.rail .nav-item,
.rail .rail-toggle {
  justify-content: center;
  padding-inline: 0;
}
.rail .panel-icon {
  transform: rotate(180deg);
}
.rail .lead-badge {
  position: absolute;
  top: var(--space-1);
  right: var(--space-2);
  min-width: 0;
  width: var(--space-2);
  height: var(--space-2);
  padding: 0;
  overflow: hidden;
  text-indent: 100%;
  white-space: nowrap;
}
.rail [data-tip]::after {
  content: attr(data-tip);
  position: absolute;
  left: calc(100% + var(--space-2));
  top: 50%;
  transform: translateY(-50%);
  padding: var(--space-1) var(--space-2);
  border-radius: var(--radius);
  background: var(--p-surface-900);
  color: var(--p-surface-0);
  font-size: var(--text-xs);
  white-space: nowrap;
  opacity: 0;
  pointer-events: none;
  z-index: 20;
}
.rail [data-tip]:hover::after,
.rail [data-tip]:focus-visible::after {
  opacity: 1;
}
.tip-dismissed [data-tip]::after {
  display: none;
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
.crumbs li {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}
.crumb-sep {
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
  .rail-toggle {
    display: none;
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
