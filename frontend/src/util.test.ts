import { describe, expect, test } from 'vitest'
import type { Message, Source } from './api'
import { KIND_ICON, attachmentsOf, chatFirst, describeModel, describeSources, fmtBytes, shortName } from './util'

const message = (parts: Partial<Message>): Message => ({
  id: 'm', conversation_id: 'c', role: 'user', content: '', images: [], created_at: '', ...parts,
})

describe('fmtBytes', () => {
  test.each([
    [undefined, ''],
    [0, '0 B'],
    [1023, '1023 B'],
    [1024, '1.0 KB'],
    [10 * 1024, '10 KB'],
    [1.5 * 1024 ** 2, '1.5 MB'],
    [5000 * 1024 ** 3, '5000 GB'],
  ])('%s bytes is "%s"', (size, shown) => {
    expect(fmtBytes(size)).toBe(shown)
  })
})

describe('attachmentsOf', () => {
  test('gives the attachments of a message', () => {
    const attachments = [{ name: 'a.txt', kind: 'text' as const }]
    expect(attachmentsOf(message({ attachments, images: ['b.png'] }))).toBe(attachments)
  })

  test('falls back to the image names that old chats stored', () => {
    expect(attachmentsOf(message({ images: ['b.png'] }))).toEqual(
      [{ name: 'b.png', kind: 'image', url: '/api/uploads/b.png' }])
    expect(attachmentsOf(message({}))).toEqual([])
  })
})

test('every kind of attachment has an icon', () => {
  for (const kind of ['image', 'text', 'code', 'data', 'pdf', 'office', 'file'] as const) {
    expect(KIND_ICON[kind]).toBeTruthy()
  }
})

describe('describeModel', () => {
  test.each([
    ['its size and what it can do', '12B', ['completion', 'vision', 'tools', 'thinking'], '12B · Chat, pictures, tools, thinking'],
    ['only the size, when Ollama does not say more', '3.2B', [], '3.2B'],
    ['what a model that only reads pages is for', '2.9B', ['completion', 'vision', 'ocr'], '2.9B · Reads scanned pages, not for chatting'],
    ['nothing about abilities that mean nothing to people', '', ['completion', 'insert'], 'Chat'],
  ])('says %s', (_, parameter_size, capabilities, shown) => {
    expect(describeModel({ parameter_size, capabilities })).toBe(shown)
  })
})

test('models that only read pages come last, so that none is chosen by itself', () => {
  const models = [['glm-ocr', 'ocr'], ['a', 'completion'], ['other-ocr', 'ocr'], ['b']].map(([name, ...capabilities]) => ({ name: name!, capabilities }))
  expect(chatFirst(models).map(m => m.name)).toEqual(['a', 'b', 'glm-ocr', 'other-ocr'])
})

describe('describeSources', () => {
  const pages = (name: string, ...numbers: number[]): Source => ({ name, pages: numbers, parts: numbers.length, of: 60 })
  const sheet: Source = { name: 'orders.csv', pages: [], parts: 3, of: 120 }
  const unused = (name: string): Source => ({ name, pages: [], parts: 0, of: 9 })

  test.each([
    ['one page', [pages('a.pdf', 4)], 'a.pdf (page 4)'],
    ['pages in a row', [pages('a.pdf', 1, 2, 3, 12, 47, 48)], 'a.pdf (pages 1–3, 12, 47, 48)'],
    ['a file without pages', [sheet], 'orders.csv (3 of 120 parts)'],
    ['a short file, given whole', [pages('a.pdf', 4), { name: 'b.txt', pages: [], parts: 1, of: 1 }], 'a.pdf (page 4), b.txt (all)'],
    ['files that were not used', [sheet, unused('x.pdf'), unused('y.pdf')], 'orders.csv (3 of 120 parts); nothing from x.pdf, y.pdf'],
    ['many files that were not used', [sheet, ...'abcde'.split('').map(unused)], 'orders.csv (3 of 120 parts); nothing from 5 other files'],
    ['nothing at all', [unused('x.pdf')], 'nothing from x.pdf'],
    ['no long files', [], ''],
  ])('%s', (_, sources, shown) => {
    expect(describeSources(sources)).toBe(shown)
  })
})

test('the button for a model has no room for its publisher', () => {
  expect(shortName('hf.co/onnx-community/whisper-base:int8')).toBe('whisper-base:int8')
  expect(['gemma4:12b', 'someone/model:7b', ''].map(shortName)).toEqual(['gemma4:12b', 'someone/model:7b', ''])
})
