/// <reference types="vite/client" />
import { describe, expect, test } from 'vitest'
import { ACCENTS, asColour, contrast, shades, type Theme } from './accent'
import css from './styles.css?raw'

/** The colours a theme gives its surfaces and texts, read from styles.css. */
function palette(theme: Theme): Record<string, string> {
  const block = css.split(theme === 'dark' ? "[data-theme='dark'] {" : ':root {')[1]!.split('}')[0]!
  return Object.fromEntries([...block.matchAll(/--([\w-]+): (#[0-9a-f]{6});/g)].map(m => [m[1], m[2]]))
}

const SURFACES = ['bg', 'bg-panel', 'surface', 'surface-2', 'hover']
const AWKWARD = ['#ffff00', '#ffffff', '#000000', '#00ff00', '#ff0000', '#0000ff', '#ffc0cb', '#808080']

describe.each(['light', 'dark'] as const)('in the %s theme', theme => {
  const colours = palette(theme)

  test.each([...ACCENTS.map(a => a.colour), ...AWKWARD])('%s can be read everywhere it is used', colour => {
    const { accent, fill, hover, soft, strong } = shades(colour, theme)
    for (const surface of SURFACES) expect(contrast(accent, colours[surface]!), surface).toBeGreaterThanOrEqual(4.5)
    expect(contrast(accent, soft)).toBeGreaterThanOrEqual(4.5)
    expect(contrast('#ffffff', fill)).toBeGreaterThanOrEqual(4.5)
    expect(contrast('#ffffff', hover)).toBeGreaterThanOrEqual(4.5)
    for (const text of ['text', 'text-muted', 'text-faint']) {
      expect(contrast(colours[text]!, soft), text).toBeGreaterThanOrEqual(4.5)
    }
    expect(contrast(colours.text!, strong)).toBeGreaterThanOrEqual(4.5)
  })

  test('texts can be read on every surface', () => {
    for (const text of ['text', 'text-muted', 'text-faint', 'danger', 'ok']) {
      for (const surface of SURFACES) {
        expect(contrast(colours[text]!, colours[surface]!), `${text} on ${surface}`).toBeGreaterThanOrEqual(4.5)
      }
    }
  })

  test('the colours to pick from differ from each other', () => {
    expect(new Set(ACCENTS.map(a => shades(a.colour, theme).fill)).size).toBe(ACCENTS.length)
  })
})

test('a colour that can be read already is used as it is', () => {
  expect(shades('#7a1f35', 'light')).toMatchObject({ accent: '#7a1f35', fill: '#7a1f35' })
})

test('anything but a colour gives the first one', () => {
  expect(asColour('#9E1B40')).toBe('#9e1b40')
  for (const value of [null, '', 'red', '#fff', 'url(https://example.org)']) expect(asColour(value)).toBe('#7a1f35')
})
