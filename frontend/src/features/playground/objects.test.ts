import { expect, test } from 'vitest'
import type { FoundObject } from '../../api'
import { amount, coloursFor, isCertain, kindsIn, percent, seenIn, type Seen } from './objects'

const found = (name: string, score: number): FoundObject => ({ name, score, box: [0, 0, 1, 1] })
const seen = (...items: FoundObject[]): Seen => ({ picture: 'a.png', items })

test('each line of a result is a picture', () => {
  const pictures = [seen(found('cat', 0.9)), seen()]
  expect(seenIn(pictures.map(p => `${JSON.stringify(p)}\n`).join(''))).toEqual(pictures)
  expect(seenIn('')).toEqual([])
})

test('what is shown as 50% counts as 50%', () => {
  for (const [score, shown] of [[0.4999, '49%'], [0.5, '50%'], [0.29, '29%'], [0.57, '57%'], [1, '100%']] as const) {
    expect(percent(score)).toBe(shown)
    expect(isCertain(found('cat', score), parseInt(shown))).toBe(true)
    expect(isCertain(found('cat', score), parseInt(shown) + 1)).toBe(false)
  }
})

test('the kinds are counted in all pictures, from the minimum certainty on', () => {
  const pictures = [seen(found('cat', 0.9), found('dog', 0.6)), seen(found('dog', 0.95), found('cat', 0.3))]
  expect(kindsIn(pictures, 50)).toEqual([{ name: 'dog', count: 2 }, { name: 'cat', count: 1 }])
  expect(kindsIn(pictures, 5)).toEqual([{ name: 'dog', count: 2 }, { name: 'cat', count: 2 }])
  expect(kindsIn(pictures, 99)).toEqual([])
})

test('a kind with all of its points has a share of the picture, and no certainty', () => {
  const kind = (name: string, share: number): FoundObject => ({ name, share, box: [0, 0, 1, 1] })
  expect([0.346, 0.0101, 0.004, 1].map(share => amount(kind('sky', share)))).toEqual(['35%', '1%', '<1%', '100%'])
  expect(amount(found('cat', 0.999))).toBe('99%')
  expect(isCertain(kind('sky', 0.01), 95)).toBe(true)
  expect(kindsIn([seen(kind('sea', 0.2), kind('sky', 0.7))], 95).map(k => k.name)).toEqual(['sky', 'sea'])
})

test('a kind has the same colour in both results', () => {
  const colour = coloursFor([[seen(found('cat', 0.9), found('dog', 0.2))], [seen(found('bird', 0.9), found('dog', 0.8))]])
  expect(['cat', 'dog', 'bird'].map(colour)).toEqual([0, 1, 2])
  const many = coloursFor([[seen(...Array.from({ length: 12 }, (_, i) => found(`kind ${i}`, 1 - i / 100)))]])
  expect([many('kind 9'), many('kind 10')]).toEqual([9, 0])
})
