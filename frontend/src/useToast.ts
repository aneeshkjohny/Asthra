import { useEffect, useState } from 'react'

/** A short message at the bottom of the window that goes away by itself. */
export function useToast() {
  const [toast, setToast] = useState<string | null>(null)

  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(null), /error/i.test(toast) ? 8000 : 2600)
    return () => clearTimeout(t)
  }, [toast])

  return { toast, setToast }
}
