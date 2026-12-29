import type { Model } from '../../api'
import type { IconName } from '../../Icon'
import { readsPages } from '../../util'
import { extractArtifact, type Artifact } from '../chat/artifact'

export type TaskId = 'make'

export interface Task {
  id: TaskId
  name: string
  icon: IconName
  group: string
  /** What a model must be able to do, in the words of Ollama. */
  needs: string
}

/** The kinds of tests. One is listed here only when it works. */
export const TASKS: Task[] = [
  { id: 'make', name: 'Generate Code', icon: 'code', group: 'Code', needs: 'completion' },
]

export const taskOf = (id: TaskId): Task => TASKS.find(t => t.id === id)!

/** The models that a test can be run with. An old Ollama does not say what its models can do. */
export function suitedTo<T extends Pick<Model, 'capabilities'>>(task: Task, models: T[]): T[] {
  return models.filter(m => !readsPages(m) && (m.capabilities.length === 0 || m.capabilities.includes(task.needs)))
}

/** The page in a reply, also while it is being written. Null if there is none that can be shown. */
export function pageIn(reply: string): Artifact | null {
  // Some models forget to put the page into a code block.
  const bare = /^\s*<(!doctype|html)[\s>]/i.test(reply)
  const page = extractArtifact(bare ? `~~~~html\n${reply}\n~~~~` : reply)
  return page?.html ? page : null
}

export function describeTime(seconds: number): string {
  if (seconds < 9.95) return `${seconds.toFixed(1)} s`
  const whole = Math.round(seconds)
  return whole < 60 ? `${whole} s` : `${Math.floor(whole / 60)} min ${whole % 60} s`
}

/** The time for today, and the day for anything older. */
export function describeWhen(time: string, now = new Date(), locale?: string): string {
  const then = new Date(time)
  return then.toDateString() === now.toDateString()
    ? then.toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit' })
    : then.toLocaleDateString(locale, { day: 'numeric', month: 'short' })
}
