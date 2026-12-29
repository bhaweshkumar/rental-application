<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { useFocusReturn } from '@/composables/useFocusReturn'
import { helpOpen, NAV_COMMANDS, paletteOpen } from '@/composables/useShortcuts'
import { useEvaluationsStore } from '@/stores/evaluations'

const MAX_EVALUATIONS = 50
interface Option { id: string; label: string; run: () => void }

const router = useRouter()
const store = useEvaluationsStore()
const input = ref<HTMLInputElement | null>(null)
const query = ref('')
const active = ref(0)
useFocusReturn(paletteOpen)

watch(paletteOpen, async (o) => {
  if (!o) return
  query.value = ''
  active.value = 0
  await nextTick()
  input.value?.focus()
  // The archived view shares this store; reloading would swap the list under Deals.
  if (!store.archived && (!store.loaded || store.error)) await store.load()
})
watch(query, () => (active.value = 0))

const go = (to: string) => () => void router.push(to)
const options = computed<Option[]>(() => {
  const q = query.value.trim().toLowerCase()
  const match = (s: string) => s.toLowerCase().includes(q)
  const commands = [
    ...NAV_COMMANDS.map((c) => ({ id: `cmd-${c.to}`, label: c.label, run: go(c.to) })),
    { id: 'cmd-help', label: 'Keyboard shortcuts', run: () => (helpOpen.value = true) },
  ]
  const evaluations = store.archived
    ? []
    : store.items
        .filter((i) => !i.archived && match(i.name))
        .slice(0, MAX_EVALUATIONS)
        .map((i) => ({ id: `eval-${i.id}`, label: i.name, run: go(`/app/deals/${encodeURIComponent(i.id)}/${i.current_step}`) }))
  return [...commands.filter((c) => match(c.label)), ...evaluations]
})

function close() {
  paletteOpen.value = false
}
function run(o: Option | undefined) {
  if (!o) return
  close()
  o.run()
}
function onKey(e: KeyboardEvent) {
  const n = options.value.length
  const handled = ['ArrowDown', 'ArrowUp', 'Enter', 'Escape', 'Tab'].includes(e.key) // Tab: the input is the only stop, so focus stays in the dialog
  if (handled) e.preventDefault()
  if (e.key === 'ArrowDown') active.value = Math.min(active.value + 1, n - 1)
  else if (e.key === 'ArrowUp') active.value = Math.max(active.value - 1, 0)
  else if (e.key === 'Enter') run(options.value[active.value])
  else if (e.key === 'Escape') close()
}
</script>

<template>
  <div v-if="paletteOpen" class="backdrop" @click.self="close">
    <div role="dialog" aria-modal="true" aria-label="Command palette" class="panel" data-testid="command-palette" @keydown="onKey">
      <input
        ref="input"
        v-model="query"
        type="text"
        role="combobox"
        aria-label="Search commands and evaluations"
        aria-expanded="true"
        aria-controls="palette-list"
        aria-autocomplete="list"
        :aria-activedescendant="options[active] ? `opt-${options[active]!.id}` : undefined"
        autocomplete="off"
      />
      <ul id="palette-list" role="listbox" aria-label="Commands and evaluations">
        <li
          v-for="(o, i) in options"
          :id="`opt-${o.id}`"
          :key="o.id"
          role="option"
          :aria-selected="i === active"
          :class="{ active: i === active }"
          @click="run(o)"
          @mousemove="active = i"
        >{{ o.label }}</li>
      </ul>
      <p v-if="options.length === 0" role="status">No matches</p>
      <p v-if="store.archived" role="status">Showing commands only while archived evaluations are open.</p>
      <p v-if="store.error" role="status" class="error">Could not load evaluations: {{ store.error }}</p>
    </div>
  </div>
</template>

<style scoped>
.backdrop { position: fixed; inset: 0; z-index: 30; display: flex; justify-content: center; align-items: flex-start; background: var(--overlay-backdrop); }
.panel { position: relative; top: 10vh; width: min(32rem, calc(100vw - 2rem)); padding: var(--space-3); border-radius: var(--radius); background: var(--color-surface); color: var(--color-text); box-shadow: var(--shadow-overlay); }
input { box-sizing: border-box; width: 100%; min-height: 44px; padding: 0 var(--space-3); font: inherit; }
ul { max-height: 50vh; margin: var(--space-2) 0 0; padding: 0; overflow-y: auto; list-style: none; }
li { min-height: 44px; display: flex; align-items: center; padding: 0 var(--space-3); border-radius: var(--radius); font-size: var(--text-sm); cursor: pointer; }
li.active { background: var(--p-primary-color); color: var(--p-primary-contrast-color); }
.error { color: var(--status-danger-text); font-weight: 600; }
</style>
