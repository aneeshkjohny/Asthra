import { describe, expect, test } from 'vitest'
import { describeTime, pageIn, suitedTo, taskOf } from './tasks'

const model = (name: string, ...capabilities: string[]) => ({ name, capabilities })

test('only models that can write are offered for generating code', () => {
  const models = [model('gemma4:12b', 'completion', 'vision'), model('embed', 'embedding'),
    model('glm-ocr', 'completion', 'vision', 'ocr'), model('of-an-old-ollama')]
  expect(suitedTo(taskOf('make'), models).map(m => m.name)).toEqual(['gemma4:12b', 'of-an-old-ollama'])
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
