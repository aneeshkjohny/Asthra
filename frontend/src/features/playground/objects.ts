import type { FoundObject } from '../../api'

/** What a model found in one picture. */
export interface Seen {
  picture: string // its ID
  items: FoundObject[] // the most certain first
}

/** A result, as the server saves it: one line of JSON for each picture. */
export function seenIn(content: string): Seen[] {
  return content.split('\n').filter(Boolean).map(line => JSON.parse(line) as Seen)
}

/** Rounded down: what is shown as 50% also counts as 50%. */
export const percent = (score: number) => `${Math.floor(score * 100 + 1e-6)}%`

/** How certain the model is of an object, or how much of the picture a kind has. */
export const amount = ({ score = 0, share }: FoundObject) =>
  share == null ? percent(score) : share < 0.01 ? '<1%' : `${Math.round(share * 100)}%`

export const isCertain = ({ score = 1 }: FoundObject, atLeast: number) => Math.floor(score * 100 + 1e-6) >= atLeast

/** The kinds of objects with their number, those that the model is most certain of first. They keep their place. */
export function kindsIn(seen: Seen[], atLeast: number): { name: string; count: number }[] {
  const counts = new Map<string, number>()
  const all = seen.flatMap(s => s.items).filter(item => isCertain(item, atLeast))
    .sort((a, b) => (b.score ?? b.share ?? 0) - (a.score ?? a.share ?? 0))
  for (const { name } of all) counts.set(name, (counts.get(name) ?? 0) + 1)
  return [...counts].map(([name, count]) => ({ name, count }))
}

const COLOURS = 10 // as many as there are in styles.css

/** A colour for each kind, the same in all of these results and whatever is hidden. */
export function coloursFor(results: Seen[][]): (name: string) => number {
  const names = [...new Set(results.flatMap(seen => kindsIn(seen, 0).map(kind => kind.name)))]
  return name => Math.max(names.indexOf(name), 0) % COLOURS
}
