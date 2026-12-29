export type Kind = 'bug' | 'security' | 'tip'

export interface Comment {
  line: number // counted from 1, and 0 if it is about none
  kind: Kind
  comment: string
  fix: string // what to write in place of the line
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

/** What a model said about the code, also while it is being written. Null if that is not in the form it was asked for. */
export function commentsIn(reply: string, code: string): Comment[] | null {
  const lines = linesOf(code)
  return objectsIn(reply)?.flatMap((found): Comment[] => {
    const { line, kind, comment, fix } = found as Record<string, unknown>
    if (typeof comment !== 'string' || !comment.trim()) return []
    const at = Number(line)
    const there = lines[at - 1]
    const changes = typeof fix === 'string' && !!fix.trim() && fix.trim() !== there?.trim()
    return [{
      line: there === undefined ? 0 : at,
      kind: kind === 'bug' || kind === 'security' ? kind : 'tip',
      comment: comment.trim(),
      fix: changes ? fix : '',
    }]
  }).sort((a, b) => a.line - b.line) ?? null
}
