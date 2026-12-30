import { useEffect, useRef, useState } from 'react'
import { api, type Download, type OnnxModel } from '../../api'
import { isOnnxFile } from './models'

export interface Upload { name: string; done: number; total: number; cancel: () => void }

const reason = (e: unknown) => (e instanceof Error ? e.message : String(e))

/** The models and programs on their way. It is used by the whole app, so that they go on when Settings is closed. */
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

  /** `asked`: a request to the server for a download. */
  async function start(asked: Promise<void>) {
    await asked
    await refresh()
  }

  async function drop(id: string) {
    await api.dropDownload(id).catch(() => {}) // it may have ended by itself
    await refresh()
  }

  const isComing = (name: string) => downloads.some(d => d.state === 'running' && d.name === name)

  const steps = downloads.map(d => `${d.id} ${d.state}`).join() // changes when one begins or ends

  /** Resolves to why it did not work, if it did not, and to the model if that is there at once. */
  async function addFile(name: string, file: File): Promise<{ problem?: string; model?: OnnxModel }> {
    const stop = new AbortController()
    const show = (done: number) => setUpload({ name, done, total: file.size, cancel: () => stop.abort() })
    show(0)
    try {
      const answer = await api.addOwnModel(isOnnxFile(file.name) ? 'onnx' : 'own', name, file, show, stop.signal)
      if (isOnnxFile(file.name)) {
        const model: OnnxModel = await answer.json()
        onArrived(model.name)
        return { model }
      }
      await refresh()
      return {}
    } catch (e) {
      return stop.signal.aborted ? {} : { problem: reason(e) }
    } finally {
      setUpload(null)
    }
  }

  return { downloads, upload, start, isComing, steps, drop, addFile }
}

export type Downloads = ReturnType<typeof useDownloads>
