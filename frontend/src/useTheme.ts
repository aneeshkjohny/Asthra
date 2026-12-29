import { useLayoutEffect, useState } from 'react'
import { asColour, shades, type Theme } from './accent'

/** Light or dark, and the accent colour. Both are remembered by the browser. */
export function useTheme() {
  const [theme, setTheme] = useState<Theme>(() => (localStorage.getItem('asthra-theme') === 'dark' ? 'dark' : 'light'))
  const [accent, setAccent] = useState(() => asColour(localStorage.getItem('asthra-accent')))

  // Before the page is painted, so that no other colour shows up first.
  useLayoutEffect(() => {
    const root = document.documentElement
    const { accent: text, fill, hover, soft, strong } = shades(accent, theme)
    root.setAttribute('data-theme', theme)
    root.style.setProperty('--accent', text)
    root.style.setProperty('--fill', fill)
    root.style.setProperty('--fill-hover', hover)
    root.style.setProperty('--accent-soft', soft)
    root.style.setProperty('--accent-soft-strong', strong)
    root.style.setProperty('--logo', shades(accent, 'light').accent) // on a light tile in both themes
    localStorage.setItem('asthra-theme', theme)
    localStorage.setItem('asthra-accent', accent)
  }, [theme, accent])

  const toggleTheme = () => setTheme(t => (t === 'light' ? 'dark' : 'light'))
  return { theme, setTheme, toggleTheme, accent, setAccent }
}

export type Look = ReturnType<typeof useTheme>
