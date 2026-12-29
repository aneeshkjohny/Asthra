import { describe, expect, test } from 'vitest'
import { commentsIn } from './review'

const CODE = 'def average(prices):\n    return sum(prices) / len(prices)\n'
const bug = { line: 2, kind: 'bug', comment: 'It fails for an empty list.', fix: '    return sum(prices) / (len(prices) or 1)' }
const tip = { line: 1, kind: 'tip', comment: 'Say what "prices" is: {a list}.', fix: '' }
const reply = JSON.stringify({ comments: [bug, tip] })

describe('commentsIn', () => {
  test('gives the comments in the order of the lines', () => {
    expect(commentsIn(reply, CODE)).toEqual([tip, bug])
    expect(commentsIn('Here you are:\n```json\n' + JSON.stringify({ comments: [bug] }, null, 2) + '\n```', CODE)).toEqual([bug])
  })

  test('gives those that are complete while the rest is being written, or missing', () => {
    expect(commentsIn(reply.slice(0, reply.indexOf('"kind":"tip"')), CODE)).toEqual([bug])
    expect(commentsIn('{"comments": [{"line": 2, "ki', CODE)).toEqual([])
  })

  test('tells no comments from an answer of another form', () => {
    expect(commentsIn('{"comments": []}', CODE)).toEqual([])
    expect(commentsIn('The code looks good [to me].', CODE)).toBeNull()
    expect(commentsIn('', CODE)).toBeNull()
  })

  test('puts a comment with a line that does not exist before the code', () => {
    const at = (line: unknown) => commentsIn(JSON.stringify({ comments: [{ ...tip, line }] }), CODE)![0]!.line
    expect([0, 1, 2, 3, -1, 1.5, '2', null].map(at)).toEqual([0, 1, 2, 0, 0, 0, 2, 0]) // the end of the last line begins no other
  })

  test('leaves out what says nothing', () => {
    const found = commentsIn(JSON.stringify({ comments: [
      { ...bug, comment: ' ' }, 'odd', { line: 1 },
      { ...bug, kind: 'danger', fix: 'return sum(prices) / len(prices)' }, // no change at all
    ] }), CODE)
    expect(found).toEqual([{ ...bug, kind: 'tip', fix: '' }])
  })
})
