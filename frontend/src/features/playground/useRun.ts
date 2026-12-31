import { useRef, useState } from 'react'
import { api, type ReplyEvent, type RunInput, type Stats, type TestRunDetails } from '../../api'
import { inOrderDrawn } from './draw'
import { inOrderFilmed } from './film'
import { inOrder } from './review'
import { taskOf } from './tasks'

export interface Result {
  model: string
  state: 'waiting' | 'running' | 'done' | 'stopped' | 'failed'
  about: string // what is happening, or what went wrong
  content: string
  reason?: string // why it ended, in the words of docs/reply-stream.md
  stats?: Partial<Stats>
}

const key = ({ task, text, picture, pictures, sound, file, temperature, review, draw, film, hear }: RunInput) =>
  JSON.stringify([task, text, picture, pictures, sound, hear?.language, file, temperature, task === 'review' && inOrder(review), task === 'draw' && draw && inOrderDrawn(draw),
    task === 'film' && film && inOrderFilmed(film)])

/** Running a test with one or more models and following the results. `saved` is the run they belong to. */
export function useRun(saved: string | null, onSaved: (run: string | null) => void) {
  const [results, setResults] = useState<Result[]>([]) // of one input, and one for each model
  const [madeFrom, setMadeFrom] = useState<RunInput | null>(null) // that input
  const connection = useRef<AbortController | null>(null)
  const going = useRef<{ test?: string; stopping?: boolean } | null>(null) // one that does not end with the connection

  /** The models that have no result for this input yet. */
  const missing = (input: RunInput, models: string[]) => !madeFrom || key(input) !== key(madeFrom) ? models
    : models.filter(m => !results.some(r => r.model === m && r.state === 'done'))

  /** One after the other: together they would share the graphics card, and the times would say nothing. */
  async function run(input: RunInput, models: string[]) {
    const { signal } = (connection.current = new AbortController())
    const lasting = taskOf(input.task).draws ? (going.current = {} as { test?: string; stopping?: boolean }) : (going.current = null)
    const left = missing(input, models)
    const more = !!madeFrom && key(input) === key(madeFrom) && left.length > 0 // for the results that are there already
    const todo = left.length ? left : models
    let run = more ? saved : null
    setMadeFrom(input)
    onSaved(run)
    setResults(all => [
      ...(more ? all.filter(r => !todo.includes(r.model)) : []),
      ...todo.map((model): Result => ({ model, state: 'waiting', about: 'Waits for the First Model', content: '' })),
    ])

    for (const model of todo) {
      if (signal.aborted || lasting?.stopping) return
      const change = (part: Partial<Result>) => {
        if (!signal.aborted) setResults(all => all.map(r => (r.model === model ? { ...r, ...part } : r)))
      }
      let content = ''
      const follow = (event: ReplyEvent) => {
        if (event.type === 'started') {
          if (lasting) lasting.test = event.test
          if (lasting?.stopping) void api.stopTest(event.test).catch(() => {})
        } else if (event.type === 'status') change({ about: lasting?.stopping ? 'Stopping…' : event.text })
        else if (event.type === 'thinking') change({ about: 'Thinking…' })
        else if (event.type === 'delta') change({ about: 'Writing…', content: (content += event.text) })
        else if (event.type === 'objects') {
          const { picture, items } = event
          change({ content: (content += `${JSON.stringify({ picture, items })}\n`) })
        } else if (event.type === 'depth') {
          const { picture, map } = event
          change({ content: (content += `${JSON.stringify({ picture, map })}\n`) })
        } else if (event.type === 'heard') {
          const { from, to, text } = event
          change({ content: (content += `${JSON.stringify({ from, to, text })}\n`) })
        } else if (event.type === 'made') change({ content: (content += `${JSON.stringify({ file: event.file })}\n`) })
        else if (event.type === 'error') {
          change({ state: 'failed', about: lasting && event.code === 'interrupted'
            ? 'The connection to Asthra was lost. If it still runs, it finishes this. Look under Earlier Runs.' : event.text })
        } else if (event.type === 'done' && event.reason === 'stopped') change({ state: 'stopped', about: 'Stopped' })
        else if (event.type === 'done') {
          change({ state: 'done', about: '', reason: event.reason, stats: event.stats })
          run = event.run ?? run
          if (event.run) onSaved(run)
        }
      }
      change({ state: 'running', about: 'Waiting for the model…' })
      try {
        await (run ? api.addResult(run, model, follow, signal) : api.run({ ...input, model }, follow, signal))
      } catch (e) {
        change({ state: 'failed', about: e instanceof Error ? e.message : String(e) })
      }
    }
  }

  /** Hang up. The server then ends the test, and those that wait are not started. A lasting one has to be told. */
  function stop() {
    if (going.current) {
      going.current.stopping = true
      if (going.current.test) void api.stopTest(going.current.test).catch(() => {}) // it was just done, or the connection is lost
      setResults(all => all.filter(r => r.state !== 'waiting').map(r => (r.state === 'running' ? { ...r, about: 'Stopping…' } : r)))
      return
    }
    connection.current?.abort()
    setResults(all => all.filter(r => r.state !== 'waiting').map(r => (r.state === 'running' ? { ...r, state: 'stopped', about: 'Stopped' } : r)))
  }

  /** Show what was saved earlier. */
  function show(input: RunInput, { results: old }: TestRunDetails) {
    setMadeFrom(input)
    setResults([...new Map(old.map(({ model, content, stats: { reason, ...stats } }): [string, Result] => [
      model, { model, state: 'done', about: '', content, reason, stats }])).values()])
  }

  return { results, madeFrom, running: results.some(r => r.state === 'running' || r.state === 'waiting'), missing, run, stop, show }
}
