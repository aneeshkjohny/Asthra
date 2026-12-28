import { describe, expect, test } from 'vitest'
import { extractArtifact, withPreviewPolicy } from './artifact'

const fence = (lang: string, code: string) => '```' + lang + '\n' + code + '\n```'

describe('extractArtifact', () => {
  test('finds nothing in plain text or in code it cannot show', () => {
    expect(extractArtifact('')).toBeNull()
    expect(extractArtifact('Just words, with <b>a tag</b> in them.')).toBeNull()
    expect(extractArtifact(fence('python', 'print(1)'))).toBeNull()
  })

  test('wraps an html fragment in a page and titles it from its heading', () => {
    const artifact = extractArtifact(`Here:\n\n${fence('html', '<h1>Timer</h1>')}\n\nDone.`)!
    expect(artifact).toMatchObject({ type: 'html', code: '<h1>Timer</h1>', title: 'Timer' })
    expect(artifact.html).toContain('<body><h1>Timer</h1></body>')
  })

  test('keeps a whole document as it is, and prefers it to a longer fragment', () => {
    const whole = '<!DOCTYPE html><title>Board</title><p>x</p>'
    const artifact = extractArtifact(`${fence('html', '<p>' + 'y'.repeat(500) + '</p>')}\n${fence('html', whole)}`)!
    expect(artifact).toMatchObject({ html: whole, title: 'Board' })
  })

  test('takes what there is of a block that was never closed', () => {
    expect(extractArtifact('```html\n<p>half a page')?.code).toBe('<p>half a page')
  })

  test('cannot render a component', () => {
    expect(extractArtifact(fence('jsx', '<App />'))).toMatchObject({ type: 'code', html: '' })
  })
})

describe('the preview', () => {
  const POLICY = '<!doctype html><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '

  test.each([
    ['fragment', fence('html', '<img src="https://example.com/a.png">')],
    ['document', fence('html', '<!doctype html><html><head><script src="https://example.com/x.js"></script></head></html>')],
    ['drawing', fence('svg', '<svg viewBox="0 0 1 1"></svg>')],
    ['xml', fence('xml', '<circle r="1"/>')],
  ])('puts the no-network policy before a %s', (_, reply) => {
    const { html } = extractArtifact(reply)!
    const framed = withPreviewPolicy(html)
    expect(framed.startsWith(POLICY)).toBe(true)
    expect(framed.endsWith(html)).toBe(true)
    const policy = framed.slice(0, framed.length - html.length)
    expect(policy).not.toMatch(/https?:(?!-)|\*|'self'/) // nothing may be loaded from anywhere
  })
})
