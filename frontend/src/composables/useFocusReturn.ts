import { watch, type Ref } from 'vue'

// Sync flush so the opener is captured before the dialog moves focus into itself.
export function useFocusReturn(open: Ref<boolean>) {
  let opener: HTMLElement | null = null
  watch(open, (isOpen) => {
    if (isOpen) opener = document.activeElement instanceof HTMLElement ? document.activeElement : null
    else opener?.focus()
  }, { flush: 'sync' })
}
