/** The accent colour. One colour is chosen; every shade the app needs is worked out from it. */
export type Theme = 'light' | 'dark'

export const ACCENTS = [
  { name: 'Burgundy', colour: '#7a1f35' },
  { name: 'Wine', colour: '#5a182b' },
  { name: 'Ruby', colour: '#9e1b40' },
  { name: 'Cobalt', colour: '#2446b0' },
  { name: 'Forest', colour: '#1f5c3d' },
  { name: 'Graphite', colour: '#3d4450' },
] as const

const READABLE = 4.5 // the contrast that WCAG AA asks for between a text and what is behind it
const WHITE = '#ffffff'
/** The surface in styles.css on which the accent is hardest to read (--hover), and the usual one (--surface). */
const SURFACES = {
  light: { hardest: '#e7dee0', usual: '#ffffff' },
  dark: { hardest: '#32272b', usual: '#271e21' },
}

/** The saved or typed value if it is a colour, else the first of the list. */
export function asColour(value: string | null): string {
  return value && /^#[0-9a-f]{6}$/i.test(value) ? value.toLowerCase() : ACCENTS[0].colour
}

const channels = (hex: string) => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255) as [number, number, number]
const toHex = (rgb: number[]) => '#' + rgb.map(c => Math.round(c * 255).toString(16).padStart(2, '0')).join('')

function luminance(hex: string): number {
  const [r, g, b] = channels(hex).map(c => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)) as [number, number, number]
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

/** How well two colours can be told apart: from 1 (the same) to 21 (black and white). */
export function contrast(a: string, b: string): number {
  const [x, y] = [luminance(a), luminance(b)]
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05)
}

/** This much of a colour, on top of another one. */
function mix(colour: string, share: number, on: string): string {
  const under = channels(on)
  return toHex(channels(colour).map((c, i) => c * share + under[i]! * (1 - share)))
}

function toHsl(hex: string): [number, number, number] {
  const [r, g, b] = channels(hex)
  const max = Math.max(r, g, b)
  const min = Math.min(r, g, b)
  const l = (max + min) / 2
  const d = max - min
  if (!d) return [0, 0, l]
  const h = max === r ? ((g - b) / d + 6) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4
  return [h * 60, d / (1 - Math.abs(2 * l - 1)), l]
}

function fromHsl(h: number, s: number, l: number): string {
  const a = s * Math.min(l, 1 - l)
  return toHex([0, 8, 4].map(n => {
    const k = (n + h / 30) % 12
    return l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1))
  }))
}

export interface Shades {
  accent: string // text and icons
  fill: string // behind white text, such as on a button
  hover: string // the fill under the pointer
  soft: string // behind selected things
  strong: string // the same, a little stronger
}

/** Keeps the hue, and makes the colour lighter or darker until everything can be read. */
export function shades(colour: string, theme: Theme): Shades {
  const [h, s, l] = toHsl(colour)
  const { hardest, usual } = SURFACES[theme]
  const dark = theme === 'dark'

  // Dark burgundy would vanish on a dark page, so fills start a little lighter there.
  let fillAt = dark ? Math.max(0.3, Math.min(l + 0.12, 0.6)) : l
  const fillS = dark ? s * 0.85 : s
  const fillOf = (at: number) => (at === l && !dark ? colour : fromHsl(h, fillS, at))
  while (contrast(WHITE, fillOf(fillAt)) < READABLE) fillAt -= 0.01
  const fill = fillOf(fillAt)

  const soft = mix(fill, dark ? 0.2 : 0.1, usual)
  let textAt = dark ? Math.max(l, 0.76) : l
  const textOf = (at: number) => (at === l && !dark ? colour : fromHsl(h, dark ? s * 0.95 : s, Math.min(1, Math.max(0, at))))
  const readable = (text: string) => Math.min(contrast(text, hardest), contrast(text, soft)) >= READABLE
  while (!readable(textOf(textAt))) textAt += dark ? 0.01 : -0.01 // ends at the latest with white or black

  return {
    accent: textOf(textAt),
    fill,
    hover: fromHsl(h, fillS, Math.max(0, fillAt - 0.05)),
    soft,
    strong: mix(fill, dark ? 0.32 : 0.18, usual),
  }
}
