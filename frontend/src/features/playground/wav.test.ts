import { expect, test } from 'vitest'
import { clock, heights, mixed, toWav } from './wav'

const numbers = (file: ArrayBuffer) => [...new Int16Array(file.slice(44))]

test('a WAV file says what is in it', () => {
  const file = toWav(new Float32Array(3))
  const view = new DataView(file)
  const word = (at: number) => String.fromCharCode(...new Uint8Array(file, at, 4))
  expect([word(0), word(8), word(12), word(36)]).toEqual(['RIFF', 'WAVE', 'fmt ', 'data'])
  expect([view.getUint32(4, true), view.getUint32(16, true), view.getUint32(40, true)]).toEqual([42, 16, 6])
  expect([view.getUint16(20, true), view.getUint16(22, true), view.getUint32(24, true)]).toEqual([1, 1, 16_000])
  expect([view.getUint32(28, true), view.getUint16(32, true), view.getUint16(34, true)]).toEqual([32_000, 2, 16])
  expect(file.byteLength).toBe(50)
})

test('values at the limits and beyond do not turn over', () => {
  expect(numbers(toWav(new Float32Array([0, 1, -1, 1.5, -7, 0.5, NaN])))).toEqual([0, 32767, -32768, 32767, -32768, 16384, 0])
})

test('the channels become one, as loud as before', () => {
  expect([...mixed([new Float32Array([1, 0.5]), new Float32Array([0, 0.5])])]).toEqual([0.5, 0.5])
  const one = new Float32Array([0.25])
  expect(mixed([one])).toBe(one)
})

test('the bars show the loudest value of each part, the loudest of all as 1', () => {
  expect(heights(new Float32Array([0.1, -0.5, 0, 0, 0.25, 0]), 3)).toEqual([1, 0, 0.5])
  expect(heights(new Float32Array(4), 2)).toEqual([0, 0])
  expect(heights(new Float32Array([1]), 3)).toHaveLength(3)
  expect(heights(new Float32Array(), 2)).toEqual([0, 0])
})

test('a time is written as on a clock', () => {
  expect([0, 9.9, 75, 1800].map(clock)).toEqual(['0:00', '0:09', '1:15', '30:00'])
})
