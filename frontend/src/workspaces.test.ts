import { describe, expect, test } from 'vitest'
import { WORKSPACES, workspaceFor, type WorkspaceId } from './workspaces'

const ALL = WORKSPACES.map(w => w.id)
const model = (name: string, ...capabilities: string[]) => ({ name, capabilities })

describe('workspaceFor', () => {
  test.each<[string, WorkspaceId, ReturnType<typeof model>]>([
    ['a model for chatting', 'chat', model('llama3.2:3b', 'completion', 'tools')],
    ['a model that also reads pictures', 'chat', model('gemma4:12b', 'completion', 'vision')],
    ['a model of an Ollama that lists no capabilities', 'chat', model('m1')],
    ['a model that finds objects', 'detect', model('warehouse.onnx', 'detect')],
    ['a model that finds objects, whatever its name', 'detect', model('barcode.onnx', 'detect')],
    ['a model for coding', 'code', model('qwen3-coder:30b', 'completion', 'tools')],
    ['another model for coding', 'code', model('Devstral:24b', 'completion', 'tools')],
  ])('%s opens in %s', (_, workspace, m) => {
    expect(workspaceFor(m, ALL)).toBe(workspace)
  })

  test('a workspace that is not ready is never opened by itself', () => {
    expect(workspaceFor(model('warehouse.onnx', 'detect'), ['chat', 'code'])).toBe('chat')
    expect(workspaceFor(model('qwen3-coder:30b'), ['chat', 'detect'])).toBe('chat')
  })

  test('without a model it is the chat', () => {
    expect(workspaceFor(undefined, ALL)).toBe('chat')
  })
})
