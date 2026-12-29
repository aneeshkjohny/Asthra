import { afterEach, describe, expect, test, vi } from 'vitest'
import { api, type ReplyEvent } from './api'

const bytes = (text: string) => new TextEncoder().encode(text)
const event = (data: object) => `data: ${JSON.stringify(data)}\n\n`
const DONE = { type: 'done', reason: 'stop' }
const START = event({ type: 'status', text: '', protocol: 1 })

/** Make the server answer with a stream that arrives in exactly these pieces. */
function serve(...pieces: (string | Uint8Array)[]) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(new ReadableStream({
    start(controller) {
      for (const piece of [START, ...pieces]) controller.enqueue(typeof piece === 'string' ? bytes(piece) : piece)
      controller.close()
    },
  }))))
}

async function turn() {
  const events: ReplyEvent[] = []
  await api.turn('c1', { content: 'hi', model: 'm', think: false, tools: false }, event => events.push(event))
  return { events: events.slice(1) } // without START
}

afterEach(() => vi.unstubAllGlobals())

describe('api.turn', () => {
  test('skips a damaged line and carries on', async () => {
    serve(event({ type: 'delta', text: 'a' }), 'data: {"typ\n\n', event({ type: 'delta', text: 'b' }), event(DONE))
    expect((await turn()).events).toEqual([
      { type: 'delta', text: 'a' }, { type: 'delta', text: 'b' }, DONE])
  })

  test('puts together a line that arrives in two pieces', async () => {
    serve('data: {"type":"delta","te', 'xt":"hello"}\n\n' + event(DONE))
    expect((await turn()).events[0]).toEqual({ type: 'delta', text: 'hello' })
  })

  test('puts together a character that arrives in two pieces', async () => {
    const line = bytes(event({ type: 'delta', text: 'é' }))
    const middle = line.indexOf(0xc3) + 1
    serve(line.slice(0, middle), line.slice(middle), event(DONE))
    expect((await turn()).events[0]).toEqual({ type: 'delta', text: 'é' })
  })

  test('reports a stream that stops without saying it is done', async () => {
    serve(': waiting\n\n', event({ type: 'warning', text: 'w' }), event({ type: 'delta', text: 'half' }))
    const { events } = await turn()
    expect(events[events.length - 1]).toMatchObject({ code: 'interrupted' })
  })

  test('does not add to an error the server has reported', async () => {
    const error = { type: 'error', text: 'out of memory', code: 'model_error' }
    serve(event(error))
    expect((await turn()).events).toEqual([error])
  })

  test('reports a connection that is lost', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(new ReadableStream({
      start(controller) {
        controller.enqueue(bytes(START + event({ type: 'delta', text: 'half' })))
      },
      pull(controller) {
        controller.error(new TypeError('network error'))
      },
    }))))
    const { events } = await turn()
    expect(events[events.length - 1]).toMatchObject({ code: 'interrupted' })
  })

  test('says so when the page and the server speak different versions', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(event({ type: 'status', text: '', protocol: 2 }) + event(DONE))))
    const events: ReplyEvent[] = []
    await api.turn('c1', { model: 'm', think: false, tools: false }, event => events.push(event))
    expect(events).toMatchObject([{ type: 'error', code: 'protocol' }])
  })

  test('sends only the new message', async () => {
    serve(event(DONE))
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
