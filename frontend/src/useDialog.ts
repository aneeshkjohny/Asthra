import { useEffect, useRef } from 'react'

const FOCUSABLE = 'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'

/**
 * Attach the returned ref to a dialog's root: focus moves into it, Tab stays inside,
 * and focus returns to where it was when the dialog closes.
 */
export function useDialog<T extends HTMLElement>() {
  const ref = useRef<T>(null)
  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    const before = document.activeElement as HTMLElement | null
    dialog.focus()
    function onKey(e: KeyboardEvent) {
      if (e.key !== 'Tab' || !dialog) return
      const items = Array.from(dialog.querySelectorAll<HTMLElement>(FOCUSABLE))
        .filter(el => !el.hasAttribute('disabled') && el.offsetParent !== null)
      if (items.length === 0) return
      const first = items[0]
      const last = items[items.length - 1]
      const current = document.activeElement
      // Switching views removes the focused button and drops focus on the page behind.
      const lost = !dialog.contains(current)
      if (e.shiftKey && (lost || current === first || current === dialog)) { e.preventDefault(); last.focus() }
      else if (!e.shiftKey && (lost || current === last)) { e.preventDefault(); first.focus() }
    }
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('keydown', onKey)
      before?.focus()
    }
  }, [])
  return ref
}
