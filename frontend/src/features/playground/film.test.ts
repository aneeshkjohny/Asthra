import { expect, test } from 'vitest'
import { aboutHowLong, expected, inOrderFilmed, moments } from './film'

const time = (seconds: number, steps: number, duration_s: number, model = 'a') => ({ model, seconds, steps, duration_s })

test('the same length and steps take as long as the last time', () => {
  const times = [time(2, 20, 100), time(2, 20, 300), time(1, 20, 10), time(2, 20, 7, 'b')]
  expect(expected(times, 'a', 2, 20)).toBe(100)
  expect(expected(times, 'b', 2, 20)).toBe(7)
})

test('for another length or number of steps it goes by the most similar one', () => {
  const times = [time(1, 20, 60), time(4, 20, 600)]
  expect(expected(times, 'a', 5, 20)).toBeCloseTo(600 * 81 / 65)
  expect(expected(times, 'a', 1, 10)).toBeCloseTo(30)
})

test('without an earlier video of this model nothing is known', () => {
  expect(expected([time(2, 20, 100)], 'c', 2, 20)).toBeNull()
  expect(expected([], 'a', 2, 20)).toBeNull()
})

test('a time that is only expected is not said to the second', () => {
  expect(aboutHowLong(4)).toBe('10 seconds')
  expect(aboutHowLong(43)).toBe('40 seconds')
  expect(aboutHowLong(58)).toBe('1 minute')
  expect(aboutHowLong(100)).toBe('2 minutes')
  expect(aboutHowLong(3700)).toBe('1 hour and 2 minutes')
  expect(aboutHowLong(7200)).toBe('2 hours')
})

test('the frames below a video are spread over all of it', () => {
  expect(moments(2, 4)).toEqual([0, 0.5, 1, 1.5])
  expect(moments(0, 4)).toEqual([])
  expect(moments(Infinity, 4)).toEqual([])
})

test('settings are the same whatever their order', () => {
  const saved = JSON.parse('{"seed": 7, "seconds": 2, "shape": "landscape"}')
  expect(inOrderFilmed(saved)).toEqual(inOrderFilmed({ shape: 'landscape', seconds: 2, steps: undefined, seed: 7 }))
  expect(inOrderFilmed(saved)).not.toEqual(inOrderFilmed({ shape: 'landscape', seconds: 3, seed: 7 }))
})
