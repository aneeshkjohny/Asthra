import { useState } from 'react'
import { nameFor } from './models'
import type { Downloads } from './useDownloads'

/** A model that somebody trained or converted themselves, from a file. */
export function OwnModel({ arriving, onClose }: { arriving: Downloads; onClose: () => void }) {
  const [file, setFile] = useState<File | null>(null)
  const [name, setName] = useState('')
  const [problem, setProblem] = useState('')

  async function pick(picked: File | null) {
    setProblem('')
    setFile(null)
    if (!picked) return
    // Checked here as well: the server would only say so after the whole file was sent.
    if (await picked.slice(0, 4).text() !== 'GGUF') {
      setProblem('This is not a GGUF file. Convert the model to GGUF first.')
      return
    }
    setFile(picked)
    setName(nameFor(picked.name))
  }

  async function add() {
    if (!file) return
    const why = await arriving.addFile(name, file)
    if (why) setProblem(why)
    else onClose()
  }

  return (
    <form className="confirm-box own-model" onSubmit={e => { e.preventDefault(); void add() }}>
      <div className="field">
        <label htmlFor="own-file">Model File</label>
        <input id="own-file" type="file" accept=".gguf" onChange={e => pick(e.target.files?.[0] ?? null)} />
        <div className="hint">
          One GGUF file with the whole model. After training, convert it with <code>convert_hf_to_gguf.py</code> of llama.cpp,
          and join a separate adapter (LoRA) with its model first. Models for detection (<code>.onnx</code>) cannot be added yet.
        </div>
      </div>
      <div className="field">
        <label htmlFor="own-name">Name</label>
        <input id="own-name" type="text" autoComplete="off" spellCheck={false} value={name} onChange={e => setName(e.target.value)} />
      </div>
      <div className="form-note bad" role="alert">{problem}</div>
      <div className="modal-actions">
        <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
        <button type="submit" className="btn btn-primary" disabled={!file || !name.trim() || !!arriving.upload}>Add Model</button>
      </div>
    </form>
  )
}
