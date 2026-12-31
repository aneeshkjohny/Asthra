/** Something that was said, with the seconds between which it was. */
export interface Sentence { from: number; to: number; text: string }

/** A result, as the server saves it: one line of JSON for each sentence. */
export const heardIn = (content: string): Sentence[] =>
  content.split('\n').filter(Boolean).map(line => JSON.parse(line) as Sentence)

/** Which sentence is said at this moment, or -1. */
export const sentenceAt = (sentences: Sentence[], at: number): number => sentences.findIndex(s => at >= s.from && at < s.to)

/** The words of a text, and what is between them. It also knows the words of languages that write no spaces. */
export function piecesOf(text: string): { text: string; word: boolean }[] {
  return [...new Intl.Segmenter(undefined, { granularity: 'word' }).segment(text)].map(s => ({ text: s.segment, word: !!s.isWordLike }))
}

/** To compare them: how a word is written does not matter. */
const wordsOf = (sentences: Sentence[]) =>
  sentences.flatMap(s => piecesOf(s.text.replace(/’/g, "'")).filter(p => p.word).map(p => p.text.toLowerCase()))

const FARTHEST = 4000 // words. Texts that differ more have hardly anything in common

/** The words of each of two results that are not in the other one, by their number in it. The fewest that explain the
 * difference: Myers, An O(ND) Difference Algorithm and Its Variations. */
export function unlikeIn(one: Sentence[], other: Sentence[]): [Set<number>, Set<number>] {
  const a = wordsOf(one), b = wordsOf(other)
  const unlikeA = new Set(a.keys()), unlikeB = new Set(b.keys())
  const most = Math.min(a.length + b.length, FARTHEST)
  // How far in `a` one gets on each diagonal with so many differences.
  const reached: Int32Array[] = []
  let now = new Int32Array(2 * most + 3)
  const middle = most + 1
  let found = false
  for (let d = 0; d <= most && !found; d++) {
    reached.push(now.slice(middle - d - 1, middle + d + 2))
    for (let k = -d; k <= d; k += 2) {
      const down = k === -d || (k !== d && now[middle + k - 1]! < now[middle + k + 1]!)
      let x = down ? now[middle + k + 1]! : now[middle + k - 1]! + 1
      while (x < a.length && x - k < b.length && a[x] === b[x - k]) x++
      now[middle + k] = x
      if (x >= a.length && x - k >= b.length) { found = true; break }
    }
  }
  if (!found) return [unlikeA, unlikeB]
  let x = a.length, y = b.length
  for (let d = reached.length - 1; d >= 0; d--) {
    const before = (k: number) => reached[d]![k + d + 1]!
    const k = x - y
    const down = k === -d || (k !== d && before(k - 1) < before(k + 1))
    const fromX = d ? (down ? before(k + 1) : before(k - 1)) : 0
    const fromY = d ? fromX - (down ? k + 1 : k - 1) : 0
    while (x > fromX && y > fromY && a[x - 1] === b[y - 1]) { unlikeA.delete(--x); unlikeB.delete(--y) }
    x = fromX
    y = fromY
  }
  return [unlikeA, unlikeB]
}

const CODES = `af am ar as az ba be bg bn bo br bs ca cs cy da de el en es et eu fa fi fo fr gl gu ha haw he hi hr ht hu hy id is it
ja jw ka kk km kn ko la lb ln lo lt lv mg mi mk ml mn mr ms mt my ne nl nn no oc pa pl ps pt ro ru sa sd si sk sl sn so sq sr su sv sw
ta te tg th tk tl tr tt uk ur uz vi yi yo yue zh`.split(/\s+/)

/** "German" for "de". Whisper calls Javanese "jw", which is no longer in use. */
export const languageName = (code: string): string =>
  new Intl.DisplayNames('en', { type: 'language' }).of(code === 'jw' ? 'jv' : code) ?? code

/** Those that Whisper was made for, by their names. */
export const LANGUAGES = CODES.map(code => ({ code, name: languageName(code) })).sort((a, b) => a.name.localeCompare(b.name))
