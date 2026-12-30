import { expect, test } from 'vitest'
import { COLOURS, depthIn, paint } from './depth'

/** How bright a colour looks, from 0 to 100 (L* of CIELAB). */
function brightness(colour: number[]): number {
  const [r, g, b] = colour.map(c => (c / 255 <= 0.04045 ? c / 255 / 12.92 : ((c / 255 + 0.055) / 1.055) ** 2.4)) as [number, number, number]
  const y = 0.2126 * r + 0.7152 * g + 0.0722 * b
  return y > 0.008856 ? 116 * Math.cbrt(y) - 16 : 903.3 * y
}

test('the colours become evenly brighter, so that they can be read without telling them apart', () => {
  const steps = Array.from({ length: 16 }, (_, i) => brightness(COLOURS[i * 17]!))
  expect(steps[0]).toBeLessThan(1)
  expect(steps[15]).toBeGreaterThan(97)
  steps.slice(1).forEach((step, i) => {
    expect(step - steps[i]!).toBeGreaterThan(3)
    expect(step - steps[i]!).toBeLessThan(10)
  })
})

test('near and far can be swapped', () => {
  const points = () => new Uint8ClampedArray([0, 0, 0, 255, 255, 255, 255, 255])
  const usual = points(), swapped = points()
  paint(usual, false)
  paint(swapped, true)
  expect([...usual]).toEqual([...COLOURS[0]!, 255, ...COLOURS[255]!, 255])
  expect([...swapped]).toEqual([...COLOURS[255]!, 255, ...COLOURS[0]!, 255])
})

test('each line of a result is a picture', () => {
  expect(depthIn('{"picture":"a.png","map":"xyz"}\n{"picture":"b.png","map":"uvw"}\n').map(d => d.map)).toEqual(['xyz', 'uvw'])
  expect(depthIn('')).toEqual([])
})
