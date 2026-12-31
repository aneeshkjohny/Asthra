import { expect, test } from 'vitest'
import { drawnIn, fileName, inOrderDrawn, newSeed, usualSteps } from './draw'

test('a result has the pictures in their order', () => {
  expect(drawnIn('{"file": "a.png"}\n{"file": "b.png"}\n')).toEqual(['a.png', 'b.png'])
  expect(drawnIn('')).toEqual([])
})

test('a saved picture is named after its description', () => {
  expect(fileName('A red fox, reading "OPEN"!')).toBe('a-red-fox-reading-open.png')
  expect(fileName('../../etc/passwd', 2)).toBe('etc-passwd-2.png')
  expect(fileName('Ein Fuchs in Köln 狐')).toBe('ein-fuchs-in-köln-狐.png')
  expect(fileName('…')).toBe('picture.png')
  expect(fileName('A fox', 0, 'webm')).toBe('a-fox.webm')
  expect(fileName('…', 0, 'webm')).toBe('video.webm')
  expect(fileName(`${'x'.repeat(49)} y`)).toBe(`${'x'.repeat(49)}.png`)
})

test('settings are the same whatever their order, and with the usual steps left out', () => {
  const saved = JSON.parse('{"seed": 7, "count": 1, "shape": "square"}')
  expect(inOrderDrawn(saved)).toEqual(inOrderDrawn({ shape: 'square', count: 1, steps: undefined, seed: 7 }))
  expect(inOrderDrawn(saved)).not.toEqual(inOrderDrawn({ shape: 'square', count: 1, steps: 8, seed: 7 }))
})

test('a new seed is one that the server takes', () => {
  const seed = newSeed()
  expect(Number.isInteger(seed) && seed >= 0 && seed < 2 ** 31).toBe(true)
})

test('it says how many steps are usual', () => {
  expect(usualSteps([{ steps: 8 }, { steps: 8 }])).toBe('8')
  expect(usualSteps([{ steps: 8 }, { steps: 25 }])).toBe('8 or 25')
  expect(usualSteps([{}])).toBe('')
})
