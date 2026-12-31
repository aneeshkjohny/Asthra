import type { FilmOptions, FilmTime } from '../../api'

/** In the order in which the server keeps them, and without what was not chosen: to compare two of them. */
export const inOrderFilmed = ({ shape, seconds, steps, seed }: FilmOptions) => [shape, seconds, steps ?? null, seed]

const work = (seconds: number, steps: number) => (seconds * 16 + 1) * steps // frames, each as often as there are steps

/** How many seconds it will take, going by the earlier video of this model that was most like it. Null if there is none. */
export function expected(times: FilmTime[], model: string, seconds: number, steps: number): number | null {
  const now = work(seconds, steps)
  const unlike = (t: FilmTime) => Math.abs(Math.log(work(t.seconds, t.steps) / now))
  const earlier = times.filter(t => t.model === model).sort((a, b) => unlike(a) - unlike(b))[0] // the newest first, if alike
  return earlier ? earlier.duration_s * now / work(earlier.seconds, earlier.steps) : null
}

const count = (n: number, what: string) => `${n} ${what}${n === 1 ? '' : 's'}`

/** 100 -> "2 minutes" */
export function aboutHowLong(seconds: number): string {
  if (seconds < 55) return count(Math.max(1, Math.round(seconds / 10)) * 10, 'second')
  const minutes = Math.max(1, Math.round(seconds / 60))
  if (minutes < 60) return count(minutes, 'minute')
  const hours = count(Math.floor(minutes / 60), 'hour')
  return minutes % 60 ? `${hours} and ${count(minutes % 60, 'minute')}` : hours
}

/** From where in a video the frames below it are, in seconds. */
export const moments = (duration: number, frames: number): number[] =>
  duration > 0 && Number.isFinite(duration) ? Array.from({ length: frames }, (_, i) => (duration * i) / frames) : []
