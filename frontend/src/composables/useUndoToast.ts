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
let held = false // pointer or focus is on the toast
let undoing = false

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
  held = true
  if (!timer) return
  remaining = Math.max(0, remaining - (Date.now() - startedAt))
  clear()
}
function resume() {
  held = false
  if (toast.value && !timer) arm(remaining || TOAST_MS)
}
function show(message: string, undo?: () => Promise<string>, failed = false) {
  toast.value = { seq: ++seq, message, undo, failed }
  // A replacement under the pointer or focus waits for resume() instead of starting a fresh 8 s.
  if (held) {
    clear()
    remaining = TOAST_MS
  } else arm(TOAST_MS)
}
async function runUndo() {
  const current = toast.value
  if (!current?.undo || undoing) return
  undoing = true
  try {
    const text = await current.undo()
    // A newer toast arrived while the request was in flight: keep it.
    if (toast.value?.seq === current.seq) {
      held = false // the focused Undo button is about to disappear
      show(text)
    }
  } catch (e) {
    // Without an Undo button: the earlier change stays and is not retried from here.
    if (toast.value?.seq === current.seq) {
      held = false
      show(e instanceof Error ? e.message : 'Could not undo.', undefined, true)
    }
  } finally {
    undoing = false
  }
}

export const useUndoToast = () => ({ toast, show, dismiss, pause, resume, runUndo })
