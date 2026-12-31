import type { DrawOptions, Model } from '../../api'

export const newSeed = () => Math.floor(Math.random() * 2 ** 31)

/** In the order in which the server keeps them, and without what was not chosen: to compare two of them. */
export const inOrderDrawn = ({ shape, count, steps, seed }: DrawOptions) => [shape, count, steps ?? null, seed]

/** The IDs of the pictures, or of the video, in a result: one JSON object on each line. */
export const drawnIn = (content: string): string[] =>
  content.split('\n').filter(Boolean).map(line => (JSON.parse(line) as { file: string }).file)

/** A name for a saved picture: "A red fox, reading!" -> "a-red-fox-reading.png" */
export function fileName(description: string, number = 0, ending = 'png'): string {
  const name = description.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-').slice(0, 50).replace(/^-+|-+$/g, '')
  return `${name || (ending === 'png' ? 'picture' : 'video')}${number ? `-${number}` : ''}.${ending}`
}

/** The usual number of steps, in words, if it is known: two models can differ. */
export function usualSteps(models: Pick<Model, 'steps'>[]): string {
  return [...new Set(models.flatMap(m => m.steps ?? []))].join(' or ')
}
