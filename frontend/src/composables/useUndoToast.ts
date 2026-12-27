import { ref } from 'vue'

export const TOAST_MS = 8000

export interface ToastState {
  seq: number
  message: string
  /** Runs the inverse action and returns the text to show as its own result; throws on failure. */
  undo?: () => Promise<string>
  failed?: boolean
}

// One module-level toast: a newer action replaces the older one, so the older undo is dropped (REQ-604).
const toast = ref<ToastState | null>(null)
let seq = 0
let timer: ReturnType<typeof setTimeout> | undefined
let remaining = TOAST_MS
let startedAt = 0

function clear() {
  clearTimeout(timer)
  timer = undefined
}
function arm(ms: number) {
  clear()
  remaining = ms
  startedAt = Date.now()
  timer = setTimeout(dismiss, ms)
}
function dismiss() {
  clear()
  toast.value = null
}
function pause() {
  if (!timer) return
  remaining = Math.max(0, remaining - (Date.now() - startedAt))
  clear()
}
function resume() {
  if (toast.value && !timer) arm(remaining || TOAST_MS)
}
function show(message: string, undo?: () => Promise<string>, failed = false) {
  toast.value = { seq: ++seq, message, undo, failed }
  arm(TOAST_MS)
}
async function runUndo() {
  const current = toast.value
  if (!current?.undo) return
  try {
    show(await current.undo())
  } catch (e) {
    // Without an Undo button: the earlier change stays and is not retried from here.
    show(e instanceof Error ? e.message : 'Could not undo.', undefined, true)
  }
}

export const useUndoToast = () => ({ toast, show, dismiss, pause, resume, runUndo })
