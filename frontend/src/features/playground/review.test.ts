import { describe, expect, test } from 'vitest'
import { chosen, commentsIn, inOrder, linesWrong, USUAL } from './review'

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

test('only comments of the kinds that were chosen are shown', () => {
  const found = commentsIn(JSON.stringify({ comments: [{ ...bug, kind: 'speed' }, { ...tip, kind: 'security' }, { ...tip, kind: 'odd' }] }), CODE)!
  expect(found.map(c => c.kind)).toEqual(['security', 'tip', 'speed'])
  expect(chosen(found, ['speed']).map(c => c.kind)).toEqual(['tip', 'speed']) // what is of no known kind is not lost
  expect(chosen(found, undefined)).toEqual(found) // a run from before there was a choice
})

test('the same choices are equal in whatever order they were made', () => {
  const one = inOrder({ depth: 'normal', last_line: 3, kinds: ['speed', 'bug'], first_line: 2 })
  const other = inOrder({ kinds: ['bug', 'speed'], depth: 'normal', first_line: 2, last_line: 3, instructions: undefined })
  expect(JSON.stringify(one)).toBe(JSON.stringify(other))
  expect(inOrder(undefined)).toEqual(inOrder(USUAL))
})

test('lines that the code does not have are pointed out', () => {
  const wrong = (first_line?: number, last_line?: number) => linesWrong({ ...USUAL, first_line, last_line }, CODE)
  expect([wrong(), wrong(1, 2), wrong(2), wrong(undefined, 1)]).toEqual(['', '', '', ''])
  expect([wrong(1, 3), wrong(3), wrong(0)]).toEqual(Array(3).fill('The code has lines 1 to 2.'))
  expect(wrong(2, 1)).toBe('The first line comes after the last one.')
  expect(linesWrong({ ...USUAL, first_line: 5 }, ' ')).toBe('') // nothing to compare it with yet
})
