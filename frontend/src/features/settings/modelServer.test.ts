import { describe, expect, test } from 'vitest'
import { destination } from './modelServer'

describe('destination', () => {
  test('knows the addresses that stay on this computer', () => {
    for (const address of ['http://localhost:11434', ' HTTP://LOCALHOST/ ', 'http://127.0.0.1:1', 'http://[::1]:11434']) {
      expect(destination(address)?.here).toBe(true)
    }
  })

  test('names every other host, and says whether the connection is encrypted', () => {
    expect(destination('http://gpu.lan:11434')).toEqual({ host: 'gpu.lan', here: false, encrypted: false })
    expect(destination('https://models.example/ollama')).toEqual({ host: 'models.example', here: false, encrypted: true })
    expect(destination('http://localhost.example')?.here).toBe(false)
    expect(destination('http://localhost@evil.example')).toEqual({ host: 'evil.example', here: false, encrypted: false })
  })

  test('cannot read half an address', () => {
    for (const address of ['', 'gpu', 'http://', 'http://x:99999']) expect(destination(address)).toBeNull()
  })
})
