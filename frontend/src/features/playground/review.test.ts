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

describe('a quoted line', () => {
  const LINES = ['def shop(name):', '    total = 0', '    for x in name:', '        total += x', '    total = 0', '', 'def last(name):', '    return  name[-1]  # of all']
  const at = (line: unknown, quote?: unknown, fix = '') => {
    const [found] = commentsIn(JSON.stringify({ comments: [{ line, quote, kind: 'bug', comment: 'Wrong.', fix }] }), LINES.join('\n'))!
    return found!
  }

  test('says where a comment belongs if the number is wrong', () => {
    expect(at(3, '        total += x')).toMatchObject({ line: 4, said: 3 })
    expect(at(99, 'def last(name):')).toMatchObject({ line: 7, said: 99 })
    expect(at(null, 'def last(name):').line).toBe(7)
    expect(at(null, 'def last(name):').said).toBeUndefined()
    expect(at(6, '8 |     return name[-1]  # of all')).toMatchObject({ line: 8, said: 6 }) // with its number, and other spaces
    expect(at(1, '\n    for x in name:\n        total += x').line).toBe(3) // the first of several
  })

  test('is the nearest one if there are several like it', () => {
    expect([1, 2, 3, 4, 5, 8].map(line => at(line, 'total = 0').line)).toEqual([2, 2, 2, 5, 5, 5])
  })

  test('can be quoted in part', () => {
    expect(at(7, 'return  name[-1]')).toMatchObject({ line: 8, said: 7 })
    expect(at(8, 'name[-1]').said).toBeUndefined()
    expect(at(4, 'def last')).toMatchObject({ line: 7, said: 4 })
  })

  test('changes nothing if it fits, says nothing, or is nearly right', () => {
    for (const quote of ['total += x', '', '  ', undefined, null, 5, 'x', 'total += xs', 'total = total + x']) {
      expect(at(4, quote)).toEqual({ line: 4, kind: 'bug', comment: 'Wrong.', fix: '' })
    }
  })

  test('that is nowhere in the code leaves the comment without a line', () => {
    expect(at(4, 'os.remove(path)')).toEqual({ line: 0, lost: 'os.remove(path)', kind: 'bug', comment: 'Wrong.', fix: '' })
  })

  test('is what a fix is compared with, and indented like', () => {
    expect(at(3, 'total += x', 'total += x').fix).toBe('') // no change at all
    expect(at(3, 'total += x', 'if x:\n    total += x\n').fix).toBe('        if x:\n            total += x')
    expect(at(4, 'total += x', '        total += 1').fix).toBe('        total += 1')
    expect(at(4, 'total += x', '4 |         total += 1').fix).toBe('        total += 1')
    expect(at(1, 'def shop(name):', 'def shop(names):').fix).toBe('def shop(names):')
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
