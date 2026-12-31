import { expect, test } from 'vitest'
import { heardIn, languageName, LANGUAGES, piecesOf, sentenceAt, unlikeIn, type Sentence } from './heard'

const said = (...texts: string[]): Sentence[] => texts.map((text, i) => ({ from: i, to: i + 1, text }))
/** The words that are marked, in both. */
const marked = (a: Sentence[], b: Sentence[]) => {
  const words = (all: Sentence[], unlike: Set<number>) => all.flatMap(s => piecesOf(s.text).filter(p => p.word).map(p => p.text)).filter((_, i) => unlike.has(i))
  const [inA, inB] = unlikeIn(a, b)
  return [words(a, inA), words(b, inB)] as const
}

test('a result is a line for each sentence', () => {
  expect(heardIn('{"from": 0, "to": 1.5, "text": "Hello."}\n{"from": 2, "to": 3, "text": "Bye."}\n')).toEqual([
    { from: 0, to: 1.5, text: 'Hello.' }, { from: 2, to: 3, text: 'Bye.' }])
  expect(heardIn('')).toEqual([])
})

test('the sentence of a moment', () => {
  const sentences = [{ from: 1, to: 2, text: 'a' }, { from: 2, to: 3, text: 'b' }, { from: 5, to: 6, text: 'c' }]
  expect([0, 1, 1.9, 2, 3, 4, 5.5, 6].map(at => sentenceAt(sentences, at))).toEqual([-1, 0, 0, 1, -1, -1, 2, -1])
})

test('the words that two models heard differently', () => {
  expect(marked(said('The cat sat.'), said('The bat sat.'))).toEqual([['cat'], ['bat']])
  expect(marked(said('One two', 'three.'), said('One two three four.'))).toEqual([[], ['four']])
  expect(marked(said('Same words'), said('Same words'))).toEqual([[], []])
  expect(marked(said('All of this'), said('Nothing alike here'))).toEqual([['All', 'of', 'this'], ['Nothing', 'alike', 'here']])
  expect(marked(said(), said('Only here'))).toEqual([[], ['Only', 'here']])
})

test('how a word is written does not make it another one', () => {
  expect(marked(said('Hello, World! It’s fine.'), said('hello world', 'it\'s FINE'))).toEqual([[], []])
})

test('words are found where they have no spaces between them', () => {
  const [a, b] = marked(said('今日は天気がいい'), said('今日は元気がいい'))
  expect(a.length).toBeGreaterThan(0)
  expect(a.length).toBeLessThan(piecesOf('今日は天気がいい').length)
  expect(b.length).toBeGreaterThan(0)
})

test('half an hour of speech is compared quickly', () => {
  const words = Array.from({ length: 6000 }, (_, i) => `w${(i * 7919) % 997}`)
  const other = words.map((w, i) => (i % 12 ? w : 'other'))
  const begin = performance.now()
  const [a] = unlikeIn(said(words.join(' ')), said(other.join(' ')))
  expect(a.size).toBeGreaterThanOrEqual(400)
  expect(a.size).toBeLessThan(900)
  expect(performance.now() - begin).toBeLessThan(3000)
})

test('two long texts without anything in common do not take all the memory', () => {
  const long = (letter: string) => said(Array.from({ length: 6000 }, (_, i) => `${letter}${i}`).join(' '))
  expect(unlikeIn(long('a'), long('b')).map(s => s.size)).toEqual([6000, 6000])
})

test('languages have names, in their order', () => {
  expect(languageName('de')).toBe('German')
  expect(LANGUAGES.length).toBeGreaterThan(95)
  const names = LANGUAGES.map(l => l.name)
  expect(names).toEqual([...names].sort((a, b) => a.localeCompare(b)))
  expect(LANGUAGES.filter(l => l.name === l.code)).toEqual([])
})
