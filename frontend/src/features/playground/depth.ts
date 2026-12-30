/**
 * Colours from far to near. Each step is about as much brighter as the one before it, so that they can also be read
 * without telling colours apart. They are ten points on the scale `magma` of matplotlib (public domain, CC0).
 */
export const SCALE = ['#000004', '#180f3d', '#440f76', '#721f81', '#9e2f7f', '#cd4071', '#f1605d', '#fd9668', '#feca8d', '#fcfdbf']

/** What a model said about one picture. */
export interface Depth {
  picture: string // its ID
  map: string // a grey PNG as base64
}

/** A result, as the server saves it: one line of JSON for each picture. */
export const depthIn = (content: string) => content.split('\n').filter(Boolean).map(line => JSON.parse(line) as Depth)

const parts = (colour: string) => [1, 3, 5].map(at => parseInt(colour.slice(at, at + 2), 16))

/** The red, green and blue for each of the 256 shades of grey, from far to near. */
export const COLOURS: readonly number[][] = Array.from({ length: 256 }, (_, grey) => {
  const at = (grey / 255) * (SCALE.length - 1), below = Math.min(Math.floor(at), SCALE.length - 2)
  const [one, other] = [parts(SCALE[below]!), parts(SCALE[below + 1]!)]
  return one.map((from, i) => Math.round(from + (other[i]! - from) * (at - below)))
})

/** Turn a grey picture into one with these colours. `swapped` is for a model that gives high numbers for what is far. */
export function paint(points: Uint8ClampedArray, swapped: boolean): void {
  for (let i = 0; i < points.length; i += 4) points.set(COLOURS[swapped ? 255 - points[i]! : points[i]!]!, i)
}
