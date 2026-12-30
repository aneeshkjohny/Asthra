import { describe, expect, test } from 'vitest'
import { byDay, dayOf, describeTime, pageIn, suitedTo, taskOf, timeOf } from './tasks'

const model = (name: string, ...capabilities: string[]) => ({ name, capabilities })

test('only models that can write are offered for generating code', () => {
  const models = [model('gemma4:12b', 'completion', 'vision'), model('embed', 'embedding'),
    model('glm-ocr', 'completion', 'vision', 'ocr'), model('of-an-old-ollama')]
  expect(suitedTo(taskOf('make'), models).map(m => m.name)).toEqual(['gemma4:12b', 'of-an-old-ollama'])
})

test('only models that see are offered for pictures', () => {
  const models = [model('llama3.2:3b', 'completion'), model('gemma4:12b', 'completion', 'vision'), model('glm-ocr', 'completion', 'vision', 'ocr')]
  expect(suitedTo(taskOf('picture'), models).map(m => m.name)).toEqual(['gemma4:12b'])
})

test('an ONNX model is only offered for what it was said to do', () => {
  const models = [{ ...model('yolo', 'detect'), program: 'onnx' as const }, { ...model('new'), program: 'onnx' as const }, { ...model('far', 'depth'), program: 'onnx' as const }]
  expect(suitedTo(taskOf('detect'), models).map(m => m.name)).toEqual(['yolo'])
  expect(suitedTo(taskOf('outline'), models)).toEqual([])
})

describe('pageIn', () => {
  const page = '<!doctype html>\n<title>Tips</title>'

  test.each([
    ['in a code block', `Here it is:\n\`\`\`html\n${page}\n\`\`\``],
    ['that is still being written', `\`\`\`html\n${page}`],
    ['without a code block', `\n${page}`],
  ])('finds a page %s', (_, reply) => {
    expect(pageIn(reply)).toMatchObject({ title: 'Tips', code: expect.stringContaining(page) })
  })

  test('finds none in a text, or in code that cannot be shown', () => {
    expect(pageIn('')).toBeNull()
    expect(pageIn('Use the <html> tag.')).toBeNull()
    expect(pageIn('```tsx\nexport const A = () => null\n```')).toBeNull()
  })
})

test('times are easy to read', () => {
  expect([0.42, 9.94, 9.96, 59.4, 59.6, 125].map(describeTime)).toEqual(['0.4 s', '9.9 s', '10 s', '59 s', '1 min 0 s', '2 min 5 s'])
})

test('runs are grouped by day, in words where there are some', () => {
  const run = (...at: [year: number, month: number, day: number, hour: number]) => ({ created_at: new Date(...at).toISOString() })
  const runs = [run(2026, 0, 1, 9), run(2026, 0, 1, 0), run(2025, 11, 31, 23), run(2025, 11, 30, 8)]
  const days = byDay(runs, new Date(2026, 0, 1, 12), 'en-GB')
  expect(days.map(([day, items]) => [day.replace(',', ''), items.length])).toEqual([['Today', 2], ['Yesterday', 1], ['Tuesday 30 December 2025', 1]])
  expect(days.flatMap(([, items]) => items)).toEqual(runs)
  expect(dayOf(runs[3]!.created_at, new Date(2025, 11, 1), 'en-GB').replace(',', '')).toBe('Tuesday 30 December')
  expect(timeOf(runs[0]!.created_at, 'en-GB')).toBe('09:00')
})
