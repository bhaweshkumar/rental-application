import { readFileSync } from 'node:fs'
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import CardGrid from '../CardGrid.vue'
import FieldRow from '../FieldRow.vue'
import KpiGrid from '../KpiGrid.vue'
import KpiTile from '../KpiTile.vue'
import PageSection from '../PageSection.vue'

const source = (name: string) => readFileSync(`${process.cwd()}/src/components/ui/${name}.vue`, 'utf8')

describe('layout primitives', () => {
  it('CardGrid and KpiGrid render their slot in an overflow-safe auto-fit grid', () => {
    const c = mount(CardGrid, { slots: { default: '<i>a</i>' } })
    expect(c.classes()).toContain('card-grid')
    expect(c.html()).toContain('<i>a</i>')
    expect(source('CardGrid')).toContain('repeat(auto-fit, minmax(min(100%, var(--card-min, 14rem)), 1fr))')
    const k = mount(KpiGrid, { slots: { default: '<i>b</i>' } })
    expect(k.classes()).toContain('kpi-grid')
    expect(source('KpiGrid')).toContain('repeat(auto-fit, minmax(min(100%, 10rem), 1fr))')
  })

  it('PageSection shows an h2 title and labels the section', () => {
    const w = mount(PageSection, { props: { title: 'Basics', id: 'basics' }, slots: { default: '<p>body</p>' } })
    expect(w.find('h2').text()).toBe('Basics')
    expect(w.find('section').attributes('aria-labelledby')).toBe('basics-h')
    expect(w.html()).toContain('<p>body</p>')
  })

  it('FieldRow wires label, hint and error to the control with aria-describedby', () => {
    const w = mount(FieldRow, {
      props: { id: 'f1', label: 'Price', hint: 'In dollars', error: 'Too low' },
      slots: { default: `<template #default="{ describedBy }"><input id="f1" :aria-describedby="describedBy" /></template>`, aside: '<em class="x">tag</em>' },
    })
    expect(w.find('label').attributes('for')).toBe('f1')
    expect(w.find('input').attributes('aria-describedby')).toBe('f1-help f1-err')
    expect(w.find('#f1-help').text()).toBe('In dollars')
    expect(w.find('#f1-err').classes()).toContain('field-error')
    expect(w.find('.x').exists()).toBe(true)
  })

  it('FieldRow omits describedby when there is no hint or error and stacks below 600px', () => {
    const w = mount(FieldRow, {
      props: { id: 'f2', label: 'Beds' },
      slots: { default: `<template #default="{ describedBy }"><input :aria-describedby="describedBy" /></template>` },
    })
    expect(w.find('input').attributes('aria-describedby')).toBeUndefined()
    const css = source('FieldRow')
    // Phase 30 D9: label above the control, one column at every width.
    expect(css).toContain('grid-template-columns: minmax(0, 1fr)')
    expect(css).not.toContain('minmax(8rem, 12rem)')
  })

  it('KpiTile shows the value, the Unknown state and the formula slot', () => {
    const ok = mount(KpiTile, { props: { label: 'Cap rate', value: '6.1%' }, slots: { formula: '<button>math</button>' } })
    expect(ok.find('.kpi-value').text()).toBe('6.1%')
    expect(ok.find('.kpi-value').classes()).toContain('num')
    expect(ok.find('button').text()).toBe('math')
    const unknown = mount(KpiTile, { props: { label: 'Cap rate', value: null } })
    expect(unknown.find('.kpi-value').text()).toBe('Unknown')
    expect(unknown.find('.kpi-formula').exists()).toBe(false)
  })

  it('uses no fixed pixel width that could overflow at 320px', () => {
    for (const n of ['CardGrid', 'KpiGrid', 'FieldRow', 'PageSection', 'KpiTile']) expect(source(n)).not.toMatch(/(?<!max-)(?<!min-)width:\s*\d+px/)
  })
})

describe('KpiGrid list mode and KpiTile attributes', () => {
  it('renders a ul with li children when as="ul"', () => {
    const w = mount(KpiGrid, { props: { as: 'ul' }, slots: { default: '<li>a</li><li>b</li>' } })
    expect(w.element.tagName).toBe('UL')
    expect(w.findAll('li')).toHaveLength(2)
    expect(mount(KpiGrid).element.tagName).toBe('DIV')
  })

  it('KpiTile ties the label id and value test id and reserves room for an action', () => {
    const w = mount(KpiTile, { props: { label: 'NOI', value: '$1', labelId: 'x-h', valueTestid: 'v' }, slots: { formula: '<button>i</button>' }, attrs: { 'aria-labelledby': 'x-h' } })
    expect(w.attributes('aria-labelledby')).toBe('x-h')
    expect(w.get('h3').attributes('id')).toBe('x-h')
    expect(w.get('[data-testid=v]').text()).toBe('$1')
    expect(w.classes()).toContain('has-action')
  })
})

describe('FieldRow error slot', () => {
  it('keeps a fixed error slot so an error does not shift the layout', () => {
    const w = mount(FieldRow, { props: { id: 'f9', label: 'X' } })
    expect(w.find('.field-row-error').exists()).toBe(true)
    expect(w.find('.field-error').exists()).toBe(false)
    expect(source('FieldRow')).toMatch(/\.field-row-error \{\s*min-height: var\(--space-5\)/)
  })
})
