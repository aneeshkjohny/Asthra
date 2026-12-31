import { useState } from 'react'
import { api, type TestRun, type TestRunDetails } from '../../api'

/** The tests that were run earlier, and which one of each kind is on screen. */
export function useRuns(onError: (message: string) => void) {
  const [runs, setRuns] = useState<TestRun[]>([])
  const [current, setCurrent] = useState<Partial<Record<TestRun['task'], string | null>>>({})
  const [opened, setOpened] = useState<TestRunDetails | null>(null) // to be shown by the playground

  const failed = (e: unknown) => onError(e instanceof Error ? e.message : String(e))
  const refresh = () => api.testRuns().then(setRuns).catch(failed)

  /** A test of this kind has begun (null), or its result was saved as part of this run. */
  function show(task: TestRun['task'], run: string | null) {
    setCurrent(all => ({ ...all, [task]: run }))
    if (run) void refresh()
  }

  async function remove(id: string) {
    try {
      await api.deleteTestRun(id)
      setCurrent(all => Object.fromEntries(Object.entries(all).filter(([, run]) => run !== id)))
      await refresh()
    } catch (e) {
      failed(e)
    }
  }

  /** One that goes on without its page. */
  const stop = (test: string) => api.stopTest(test).catch(failed)

  return { runs, current, opened, refresh, show, remove, stop, open: (id: string) => api.testRun(id).then(setOpened).catch(failed) }
}
