import { useEffect, useRef, useState } from 'react'
import { api, type Download } from '../../api'

export interface Upload { name: string; done: number; total: number; cancel: () => void }

const reason = (e: unknown) => (e instanceof Error ? e.message : String(e))

/** The models on their way. It is used by the whole app, so that they go on when Settings is closed. */
export function useDownloads(onArrived: (name: string) => void) {
  const [downloads, setDownloads] = useState<Download[]>([])
  const [upload, setUpload] = useState<Upload | null>(null) // a file on its way from the browser to Asthra
  const seen = useRef(new Set<string>()) // those that have arrived

  async function refresh() {
    try {
      const now = await api.downloads()
      for (const { id, name } of now.filter(d => d.state === 'done' && !seen.current.has(d.id))) {
        seen.current.add(id)
        onArrived(name)
        void api.dropDownload(id).catch(() => {})
      }
      setDownloads(now.filter(d => d.state !== 'done'))
    } catch {
      setDownloads(before => [...before]) // asks again
    }
  }

  useEffect(() => { void refresh() }, []) // a download goes on while nobody has the page open
  useEffect(() => {
    if (!downloads.some(d => d.state === 'running')) return
    const next = setTimeout(refresh, 1000)
    return () => clearTimeout(next)
  }, [downloads])

  async function start(name: string) {
    await api.download(name)
    await refresh()
  }

  async function drop(id: string) {
    await api.dropDownload(id).catch(() => {}) // it may have ended by itself
    await refresh()
  }

  /** Resolves to why it did not work, or to nothing. */
  async function addFile(name: string, file: File): Promise<string> {
    const stop = new AbortController()
    const show = (done: number) => setUpload({ name, done, total: file.size, cancel: () => stop.abort() })
    show(0)
    try {
      await api.addOwnModel(name, file, show, stop.signal)
      await refresh()
      return ''
    } catch (e) {
      return stop.signal.aborted ? '' : reason(e)
    } finally {
      setUpload(null)
    }
  }

  return { downloads, upload, start, drop, addFile }
}

export type Downloads = ReturnType<typeof useDownloads>
