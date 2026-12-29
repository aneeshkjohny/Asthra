import { useRef, useState } from 'react'
import { api, type RunInput, type Stats } from '../../api'

export interface Result {
  model: string
  state: 'running' | 'done' | 'stopped' | 'failed'
  about: string // what is happening, or what went wrong
  content: string
  reason?: string // why it ended, in the words of docs/reply-stream.md
  stats?: Stats
}

/** Running a test and following its result. */
export function useRun() {
  const [result, setResult] = useState<Result | null>(null)
  const connection = useRef<AbortController | null>(null)

  async function run(input: RunInput, model: string) {
    const { signal } = (connection.current = new AbortController())
    const change = (part: Partial<Result>) => {
      if (!signal.aborted) setResult(r => r && { ...r, ...part })
    }
    setResult({ model, state: 'running', about: 'Waiting for the model…', content: '' })
    let content = ''
    try {
      await api.run({ ...input, model }, event => {
        if (event.type === 'status') change({ about: event.text })
        else if (event.type === 'thinking') change({ about: 'Thinking…' })
        else if (event.type === 'delta') change({ about: 'Writing…', content: (content += event.text) })
        else if (event.type === 'error') change({ state: 'failed', about: event.text })
        else if (event.type === 'done') change({ state: 'done', about: '', reason: event.reason, stats: event.stats })
      }, signal)
    } catch (e) {
      change({ state: 'failed', about: e instanceof Error ? e.message : String(e) })
    }
  }

  /** Hang up. The server then ends the test. */
  function stop() {
    connection.current?.abort()
    setResult(r => r && { ...r, state: 'stopped', about: 'Stopped' })
  }

  return { result, run, stop }
}
