import type { ReviewOptions } from '../../api'

export const KINDS: ReviewOptions['kinds'] = ['bug', 'security', 'speed', 'clarity']
export const USUAL: ReviewOptions = { kinds: KINDS, depth: 'normal' }

/** "tip" is for a kind that is not known, and in runs from before there were four. */
export type Kind = ReviewOptions['kinds'][number] | 'tip'

export interface Comment {
  line: number // counted from 1, and 0 if it is about none
  kind: Kind
  comment: string
  fix: string // what to write in place of the line
  said?: number // the line that the model gave, if it quoted another one
  lost?: string // what it quoted, if that is nowhere in the code
}

const LONGEST = 200_000 // characters, as the server takes them

/** What is in a file with code. An error says what is wrong with it. */
export async function textOf(file: File): Promise<string> {
  const text = file.size > 4 * LONGEST ? null : (await file.text()).replace(/\r\n?/g, '\n') // as a text field has it
  if (text === null || text.length > LONGEST) throw new Error(`${file.name} is too long: a review can have 200,000 characters.`)
  if (text.includes('\0')) throw new Error(`${file.name} is not a text file.`)
  if (!text.trim()) throw new Error(`${file.name} is empty.`)
  return text
}

/** As they are numbered for the model. */
export const linesOf = (code: string) => code.trimEnd().split('\n')

/** The complete objects in the list of comments. A reply can end anywhere: it is still written, or was cut off. */
function objectsIn(reply: string): unknown[] | null {
  const list = /"comments"\s*:\s*\[/.exec(reply)
  if (!list) return null
  const found: unknown[] = []
  let depth = 0, begin = 0, quoted = false
  for (let i = list.index + list[0].length; i < reply.length; i++) {
    const c = reply[i]
    if (quoted) {
      if (c === '\\') i++
      else if (c === '"') quoted = false
    } else if (c === '"') quoted = true
    else if (c === '{' && depth++ === 0) begin = i
    else if (c === '}' && --depth === 0) {
      try {
        found.push(JSON.parse(reply.slice(begin, i + 1)))
      } catch { /* not a comment that can be read */ }
    } else if (c === ']' && depth === 0) break
  }
  return found
}

/** Models copy the number of a line as well, and change its spaces. */
const NUMBER = /^\s*\d+ \| ?/
const plain = (line: string) => line.replace(NUMBER, '').trim().replace(/\s+/g, ' ')

const wordsOf = (line: string) => line.match(/\w+/g) ?? []
function alike(quoted: string, line: string): boolean {
  const words = wordsOf(quoted), there = new Set(wordsOf(line))
  return words.length > 0 && words.filter(w => there.has(w)).length >= words.length / 2
}

/** Where a comment belongs. Small models miscount, so the line that they quote says more than its number. */
function placeOf(at: number, quote: unknown, lines: string[]): Pick<Comment, 'line' | 'said' | 'lost'> {
  const there = lines[at - 1]
  const given = { line: there === undefined ? 0 : at }
  const quoted = typeof quote === 'string' ? plain(quote.trim().split('\n')[0]!) : ''
  const same = (line: string) => plain(line) === quoted
  const inside = (line: string) => quoted.length > 3 && plain(line).includes(quoted) // less than that is in many lines
  if (!quoted || (there !== undefined && (same(there) || inside(there)))) return given

  const from = Number.isFinite(at) ? at : 1
  const nearest = (fits: (line: string) => boolean) => lines.reduce(
    (best, line, i) => ((!best || Math.abs(i + 1 - from) < Math.abs(best - from)) && fits(line) ? i + 1 : best), 0)
  const line = nearest(same) || nearest(inside)
  if (line) return at > 0 ? { line, said: at } : { line }
  return quoted.length <= 3 || (there !== undefined && alike(quoted, there)) ? given : { line: 0, lost: quoted }
}

/** A fix as it would stand in the code: models leave out how far the line is indented. */
function asWritten(fix: string, line: string): string {
  const code = fix.trimEnd().split('\n').map(l => l.replace(NUMBER, '')).join('\n')
  const indent = /^\s*/.exec(line)![0]
  return /^\s/.test(code) ? code : code.replace(/^(?=.)/gm, indent)
}

/** What a model said about the code, also while it is being written. Null if that is not in the form it was asked for. */
export function commentsIn(reply: string, code: string): Comment[] | null {
  const lines = linesOf(code)
  return objectsIn(reply)?.flatMap((found): Comment[] => {
    const { line, quote, kind, comment, fix } = found as Record<string, unknown>
    if (typeof comment !== 'string' || !comment.trim()) return []
    const place = placeOf(Number(line), quote, lines)
    const there = lines[place.line - 1] ?? ''
    const written = typeof fix === 'string' ? asWritten(fix, there) : ''
    return [{
      ...place,
      kind: KINDS.find(k => k === kind) ?? 'tip',
      comment: comment.trim(),
      fix: written.trim() === there.trim() ? '' : written,
    }]
  }).sort((a, b) => a.line - b.line) ?? null
}

/** Models also name problems of other kinds than those they were asked for. */
export const chosen = (comments: Comment[], kinds?: ReviewOptions['kinds']) =>
  comments.filter(c => c.kind === 'tip' || !kinds || kinds.includes(c.kind))

/** In one form, so that two of them can be compared. */
export function inOrder({ instructions, kinds, depth, first_line, last_line } = USUAL): ReviewOptions {
  return { instructions, kinds: KINDS.filter(k => kinds.includes(k)), depth, first_line, last_line }
}

/** Why the review cannot be about these lines, or nothing. */
export function linesWrong({ first_line: first = 1, last_line }: ReviewOptions, code: string): string {
  if (!code.trim()) return ''
  const there = linesOf(code).length
  const last = last_line ?? there
  if (Math.min(first, last) < 1 || Math.max(first, last) > there) return `The code has ${there === 1 ? 'only one line' : `lines 1 to ${there}`}.`
  return first > last ? 'The first line comes after the last one.' : ''
}
