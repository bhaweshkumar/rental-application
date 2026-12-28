import { definePreset } from '@primeuix/themes'
import Aura from '@primeuix/themes/aura'

// Calm light theme (docs/specs/2026-12-20-ui-ux-redesign-spec.md): deep-teal primary, neutral surfaces.
export const RentalPreset = definePreset(Aura, {
  semantic: {
    // Radius and focus ring read the CSS tokens in assets/tokens.css.
    borderRadius: { none: '0', xs: 'var(--radius)', sm: 'var(--radius)', md: 'var(--radius)', lg: 'var(--radius)', xl: 'var(--radius)' },
    focusRing: { width: 'var(--focus-width)', style: 'solid', color: '{primary.color}', offset: '1px', shadow: 'var(--focus-inner)' },
    // Form field density drives inputs and buttons; sm is the compact size.
    formField: {
      // Base fields are 40px tall (--control-height); sm stays compact for dense toolbars.
      paddingX: 'var(--space-3)',
      paddingY: 'calc((var(--control-height) - 1.5em) / 2 - 1px)',
      fontSize: 'var(--text-md)',
      sm: { fontSize: 'var(--text-sm)', paddingX: 'var(--space-2)', paddingY: 'var(--space-1)' },
    },
    primary: {
      50: '{teal.50}',
      100: '{teal.100}',
      200: '{teal.200}',
      300: '{teal.300}',
      400: '{teal.400}',
      500: '{teal.500}',
      600: '{teal.600}',
      700: '{teal.700}',
      800: '{teal.800}',
      900: '{teal.900}',
      950: '{teal.950}',
    },
    colorScheme: {
      light: {
        primary: {
          color: '{teal.800}',
          contrastColor: '#ffffff',
          hoverColor: '{teal.900}',
          activeColor: '{teal.950}',
        },
        surface: {
          0: '#ffffff',
          50: '{zinc.50}',
          100: '{zinc.100}',
          200: '{zinc.200}',
          300: '{zinc.300}',
          400: '{zinc.400}',
          500: '{zinc.500}',
          600: '{zinc.600}',
          700: '{zinc.700}',
          800: '{zinc.800}',
          900: '{zinc.900}',
          950: '{zinc.950}',
        },
      },
    },
  },
  components: {
    card: { root: { borderRadius: 'var(--radius-card)', shadow: 'none' }, body: { padding: 'var(--card-padding)', gap: 'var(--space-4)' }, colorScheme: { light: { root: { background: 'var(--color-surface)', color: 'var(--color-text)' } } }, css: () => '.p-card { border: var(--border); }' },
    dialog: { root: { borderRadius: 'var(--radius-card)', shadow: 'var(--shadow-overlay)' } },
    button: { root: { paddingY: 'calc((var(--control-height) - 1.5em) / 2 - 1px)', paddingX: 'var(--space-4)' }, css: () => '.p-button { font-weight: 500; }' },
    datatable: {
      headerCell: { padding: 'var(--space-2) var(--space-3)', gap: 'var(--space-1)', background: 'var(--p-surface-50)', hoverBackground: 'var(--color-hover)', color: 'var(--color-text)', hoverColor: 'var(--color-text)', borderColor: 'var(--p-surface-200)' },
      bodyCell: { padding: 'var(--space-1) var(--space-3)' },
      sortIcon: { size: 'var(--text-sm)' },
      colorScheme: {
        light: {
          root: { borderColor: 'var(--p-surface-200)' },
          row: { hoverBackground: 'var(--color-hover)', hoverColor: 'var(--color-text)' },
        },
      },
      // Row height token, type scale, and the double focus ring on sortable headers and rows.
      css: () => `
        .p-datatable { font-size: var(--text-sm); }
        .p-datatable-tbody > tr > td, .p-datatable-thead > tr > th { height: var(--row-height); }
        .p-datatable-column-header-content { display: inline-flex; align-items: center; gap: var(--space-1); }
        .p-datatable-sortable-column:focus-visible { outline: var(--focus-width) solid var(--focus-color); outline-offset: 1px; box-shadow: var(--focus-inner); }
      `,
    },
  },
})
