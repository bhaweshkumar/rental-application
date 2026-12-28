import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'

import { matchesText, sortNullsLast } from '@/tableUtils'

const rows = [
  { id: 'b', name: 'Beta', v: 2 },
  { id: 'a', name: 'Alpha', v: null as number | null },
  { id: 'c', name: 'Gamma', v: 1 },
]
const mountTable = () =>
  mount(
    { components: { DataTable, Column }, data: () => ({ rows }), template: `
      <DataTable :value="rows" data-key="id">
        <Column field="name" header="Name" sortable />
        <Column field="v" header="Value" sortable />
      </DataTable>` },
    { global: { plugins: [PrimeVue] } },
  )
const names = (w: ReturnType<typeof mountTable>) => w.findAll('tbody tr').map((r) => r.findAll('td')[0]!.text())
const header = (w: ReturnType<typeof mountTable>, i: number) => w.findAll('th')[i]!

describe('DataTable in jsdom', () => {
  it('renders rows and unsorted aria-sort', () => {
    const w = mountTable()
    expect(names(w)).toEqual(['Beta', 'Alpha', 'Gamma'])
    expect(header(w, 0).attributes('aria-sort')).toBe('none')
  })

  it('sorts on header click and exposes aria-sort', async () => {
    const w = mountTable()
    await header(w, 0).trigger('click')
    expect(names(w)).toEqual(['Alpha', 'Beta', 'Gamma'])
    expect(header(w, 0).attributes('aria-sort')).toBe('ascending')
    await header(w, 0).trigger('click')
    expect(names(w)).toEqual(['Gamma', 'Beta', 'Alpha'])
    expect(header(w, 0).attributes('aria-sort')).toBe('descending')
  })

  it('sorts by keyboard (Enter and Space) on a focusable header', async () => {
    const w = mountTable()
    expect(header(w, 0).attributes('tabindex')).toBe('0')
    await header(w, 0).trigger('keydown', { code: 'Enter' })
    expect(header(w, 0).attributes('aria-sort')).toBe('ascending')
    await header(w, 0).trigger('keydown', { code: 'Space' })
    expect(header(w, 0).attributes('aria-sort')).toBe('descending')
  })
})

describe('sortNullsLast', () => {
  it('keeps null last ascending and descending; no order keeps input order', () => {
    const r = [{ v: null }, { v: 2 }, { v: 1 }] as { v: number | null }[]
    expect(sortNullsLast(r, (x) => x.v, 1).map((x) => x.v)).toEqual([1, 2, null])
    expect(sortNullsLast(r, (x) => x.v, -1).map((x) => x.v)).toEqual([2, 1, null])
    expect(sortNullsLast(r, (x) => x.v, null)).toEqual(r)
  })
})

describe('matchesText', () => {
  it('matches case-insensitively across fields; empty matches all', () => {
    expect(matchesText('', 'x')).toBe(true)
    expect(matchesText(' MAIN ', 'Name', '12 Main St')).toBe(true)
    expect(matchesText('zzz', 'Name', null)).toBe(false)
  })
})
