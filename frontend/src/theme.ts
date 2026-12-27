import { definePreset } from '@primeuix/themes'
import Aura from '@primeuix/themes/aura'

// Calm light theme (docs/specs/2026-12-20-ui-ux-redesign-spec.md): deep-teal primary, neutral surfaces.
export const RentalPreset = definePreset(Aura, {
  semantic: {
    // Radius and focus ring read the CSS tokens in assets/tokens.css.
    borderRadius: { none: '0', xs: 'var(--radius)', sm: 'var(--radius)', md: 'var(--radius)', lg: 'var(--radius)', xl: 'var(--radius)' },
    focusRing: { width: 'var(--focus-width)', style: 'solid', color: '{primary.color}', offset: '1px', shadow: 'var(--focus-inner)' },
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
    button: { sm: { fontSize: 'var(--text-sm)', paddingX: 'var(--space-2)', paddingY: 'var(--space-1)' } },
    inputtext: { root: { fontSize: 'var(--text-md)' }, sm: { fontSize: 'var(--text-sm)', paddingX: 'var(--space-2)', paddingY: 'var(--space-1)' } },
  },
})
