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

async function turn() {
  const chunks: ChatChunk[] = []
  await api.turn('c1', { content: 'hi', model: 'm', think: false, tools: false }, chunk => chunks.push(chunk))
  return { chunks }
}

afterEach(() => vi.unstubAllGlobals())

describe('api.turn', () => {
  test('skips a damaged line and carries on', async () => {
    serve(event({ content: 'a' }), 'data: {"conte\n\n', event({ content: 'b' }), event({ done: true }))
    expect((await turn()).chunks).toEqual([{ content: 'a' }, { content: 'b' }, { done: true }])
  })

  test('puts together a line that arrives in two pieces', async () => {
    serve('data: {"cont', 'ent":"hello"}\n\n' + event({ done: true }))
    expect((await turn()).chunks[0]).toEqual({ content: 'hello' })
  })

  test('puts together a character that arrives in two pieces', async () => {
    const line = bytes(event({ content: 'é' }))
    const middle = line.indexOf(0xc3) + 1
    serve(line.slice(0, middle), line.slice(middle), event({ done: true }))
    expect((await turn()).chunks[0]).toEqual({ content: 'é' })
  })

  test('reports a stream that stops without saying it is done', async () => {
    serve(event({ progress: 'Waiting for the model…' }), event({ warning: 'w' }), event({ content: 'half' }))
    const { chunks } = await turn()
    expect(chunks[chunks.length - 1]).toMatchObject({ code: 'interrupted' })
  })

  test('does not add to an error the server has reported', async () => {
    serve(event({ error: 'out of memory', code: 'model_error' }))
    expect((await turn()).chunks).toEqual([{ error: 'out of memory', code: 'model_error' }])
  })

  test('reports a connection that is lost', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(new ReadableStream({
      start(controller) {
        controller.enqueue(bytes(event({ content: 'half' })))
      },
      pull(controller) {
        controller.error(new TypeError('network error'))
      },
    }))))
    const { chunks } = await turn()
    expect(chunks[chunks.length - 1]).toMatchObject({ code: 'interrupted' })
  })

  test('sends only the new message', async () => {
    serve(event({ done: true }))
    await turn()
    const [address, request] = vi.mocked(fetch).mock.calls[0]!
    expect(address).toBe('/api/conversations/c1/turns')
    expect(JSON.parse(request!.body as string)).toEqual({ content: 'hi', model: 'm', think: false, tools: false })
  })

  test('rejects with the reason when the message is not taken', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('{"detail":"Conversation not found"}', { status: 404 })))
    await expect(turn()).rejects.toThrow(/^Conversation not found$/)
  })
})
