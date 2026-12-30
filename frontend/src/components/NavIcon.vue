<script setup lang="ts">
// Decorative navigation icons: simple shapes drawn for this app on a 24x24 grid.
import type { NavIconName } from '@/workspaceNav'

defineProps<{ name: NavIconName | 'chevron' }>()

const PATHS: Record<NavIconName | 'chevron', string> = {
  home: 'M3 11l9-8 9 8M5 10v10h14V10M10 20v-6h4v6',
  deals: 'M3 8h18v12H3zM9 8V5h6v3M3 13h18',
  portfolio: 'M12 3v9h9M12 3a9 9 0 1 0 9 9',
  inbox: 'M3 13l3-8h12l3 8v6H3zM3 13h5l1 3h6l1-3h5',
  reports: 'M5 20v-8M12 20V5M19 20v-5M3 21h18',
  listings: 'M3 12V4h8l10 10-8 8zM7.5 8.5h.01',
  leasing: 'M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h7',
  stays: 'M3 19V6M3 14h18v5M21 14v-3a3 3 0 0 0-3-3h-7v6',
  rent: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7v10M15 9.5c-.5-1-1.5-1.5-3-1.5s-3 .8-3 2 1.5 1.8 3 2 3 .8 3 2-1.5 2-3 2-2.5-.5-3-1.5',
  maintenance: 'M3 21l9-9M13 4l7 7-3 3-7-7z',
  sales: 'M3 17l6-6 4 4 8-8M15 7h6v6',
  settings: 'M4 7h10M18 7h2M4 17h2M10 17h10M14 4v6M6 14v6',
  pipeline: 'M4 5h16M4 12h10M4 19h6',
  plus: 'M12 5v14M5 12h14',
  compare: 'M8 4v16M16 4v16M4 8l4-4 4 4M12 16l4 4 4-4',
  import: 'M12 3v12M7 10l5 5 5-5M4 20h16',
  market: 'M4 20V10M10 20V4M16 20v-7M22 20H2',
  panel: 'M3 5h18v14H3zM9 5v14M15 10l-2 2 2 2',
  chevron: 'M9 6l6 6-6 6',
}
</script>

<template>
  <svg class="nav-icon" viewBox="0 0 24 24" width="1.25em" height="1.25em" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
    <path :d="PATHS[name]" />
  </svg>
</template>

<style scoped>
.nav-icon {
  flex: none;
}
</style>
