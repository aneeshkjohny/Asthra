import { describe, expect, test } from 'vitest'
import type { Message } from './api'
import { KIND_ICON, attachmentsOf, fmtBytes } from './util'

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
  for (const kind of ['image', 'text', 'code', 'data', 'pdf', 'office', 'file']) {
    expect(KIND_ICON[kind]).toBeTruthy()
  }
})
