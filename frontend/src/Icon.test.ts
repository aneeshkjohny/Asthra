/// <reference types="vite/client" />
import { expect, test } from 'vitest'
import page from '../index.html?raw'
import file from '../../assets/logo.svg?raw'
import guides from '../../docs/images/logo.svg?raw'
import { LOGO } from './Icon'
import { ACCENTS } from './accent'
import css from './styles.css?raw'

const FILES = import.meta.glob<string>(['./**/*.{ts,tsx}', '!./**/*.test.ts'], { query: '?raw', import: 'default', eager: true })

// Emojis and symbols look different on every computer, and screen readers read them out.
const SYMBOLS = /[\u2190-\u2bff\u2039\u203a\uff0b\ufe0f\u25e6]|\p{Extended_Pictographic}/gu
const IN_TEXT = /Settings → Skills|Ctrl\/⌘\+(K|Enter)/g // written as text, where they belong

test('no emoji or symbol stands in for an icon', () => {
  expect(Object.keys(FILES).length).toBeGreaterThan(15)
  const found = Object.entries(FILES).flatMap(([file, source]) =>
    source.replace(IN_TEXT, '').split('\n').flatMap((line, i) => (line.match(SYMBOLS) ?? []).map(s => `${file}:${i + 1} ${s}`)))
  expect(found).toEqual([])
})

test('the logo is the same in the app, in the README, in the guides and in the tab of the browser', () => {
  const tab = decodeURIComponent(page)
  for (const place of [file, guides, tab]) {
    expect(place).toContain(LOGO)
    expect(place).toContain(ACCENTS[0].colour)
    expect(place).toContain('#faf6f4')
  }
  expect(css).toContain('.logo rect { fill: #faf6f4;')
})
