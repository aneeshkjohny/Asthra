import { afterEach, describe, expect, test, vi } from 'vitest'
import { api, type ChatChunk } from './api'

const bytes = (text: string) => new TextEncoder().encode(text)
const event = (data: object) => `data: ${JSON.stringify(data)}\n\n`

/** Make the server answer with a stream that arrives in exactly these pieces. */
function serve(...pieces: (string | Uint8Array)[]) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(new ReadableStream({
    start(controller) {
      for (const piece of pieces) controller.enqueue(typeof piece === 'string' ? bytes(piece) : piece)
      controller.close()
    },
  }))))
}

async function chat() {
  const chunks: ChatChunk[] = []
  const stats = await api.chat({ model: 'm', messages: [] }, chunk => chunks.push(chunk))
  return { chunks, stats }
}

afterEach(() => vi.unstubAllGlobals())

describe('api.chat', () => {
  test('skips a damaged line and carries on', async () => {
    serve(event({ content: 'a' }), 'data: {"conte\n\n', event({ content: 'b' }), event({ done: true }))
    expect((await chat()).chunks).toEqual([{ content: 'a' }, { content: 'b' }, { done: true }])
  })

  test('puts together a line that arrives in two pieces', async () => {
    serve('data: {"cont', 'ent":"hello"}\n\n' + event({ done: true }))
    expect((await chat()).chunks[0]).toEqual({ content: 'hello' })
  })

  test('puts together a character that arrives in two pieces', async () => {
    const line = bytes(event({ content: 'é' }))
    const middle = line.indexOf(0xc3) + 1
    serve(line.slice(0, middle), line.slice(middle), event({ done: true }))
    expect((await chat()).chunks[0]).toEqual({ content: 'é' })
  })

  test('reports a stream that stops without saying it is done', async () => {
    serve(event({ progress: 'Waiting for the model…' }), event({ warning: 'w' }), event({ content: 'half' }))
    const { chunks } = await chat()
    expect(chunks[chunks.length - 1]).toMatchObject({ code: 'interrupted' })
  })

  test('does not add to an error the server has reported', async () => {
    serve(event({ error: 'out of memory', code: 'model_error' }))
    expect((await chat()).chunks).toEqual([{ error: 'out of memory', code: 'model_error' }])
  })

  test('returns the statistics of a finished reply', async () => {
    const stats = { duration_s: 1, eval_count: 2, eval_duration_s: 1, prompt_eval_count: 3 }
    serve(event({ done: true, stats }))
    expect((await chat()).stats).toEqual(stats)
  })

  test('passes on the reason when the request is refused', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('Conversation not found', { status: 404 })))
    expect((await chat()).chunks).toEqual([{ error: 'Conversation not found' }])
  })
})
