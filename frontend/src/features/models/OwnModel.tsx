import { useState } from 'react'
import type { OnnxModel } from '../../api'
import { DescribeOnnx } from './DescribeOnnx'
import { isOnnxFile, nameFor } from './models'
import type { Downloads } from './useDownloads'

interface Props {
  arriving: Downloads
  onChanged: () => void
  onClose: () => void
}

/** A model that somebody trained or converted themselves, from a file. */
export function OwnModel({ arriving, onChanged, onClose }: Props) {
  const [file, setFile] = useState<File | null>(null)
  const [name, setName] = useState('')
  const [problem, setProblem] = useState('')
  const [added, setAdded] = useState<OnnxModel | null>(null) // one that has to be described

  async function pick(picked: File | null) {
    setProblem('')
    setFile(null)
    if (!picked) return
    // Checked here as well: the server would only say so after the whole file was sent.
    if (!isOnnxFile(picked.name) && await picked.slice(0, 4).text() !== 'GGUF') {
      setProblem('This is not a GGUF or ONNX file. Convert the model first.')
      return
    }
    setFile(picked)
    setName(nameFor(picked.name))
  }

  async function add() {
    if (!file) return
    setProblem('')
    const { model, problem: why } = await arriving.addFile(name, file)
    if (why) setProblem(why)
    else if (model) setAdded(model)
    else onClose()
  }

  if (added) return <DescribeOnnx added model={added} onDone={() => { onChanged(); onClose() }} />
  return (
    <form className="confirm-box own-model" onSubmit={e => { e.preventDefault(); void add() }}>
      <div className="field">
        <label htmlFor="own-file">Model File</label>
        <input id="own-file" type="file" accept=".gguf,.onnx" onChange={e => pick(e.target.files?.[0] ?? null)} />
        <div className="hint">
          <b>For chats and code</b>, one GGUF file with the whole model. After training, convert it
          with <code>convert_hf_to_gguf.py</code> of llama.cpp, and join a separate adapter (LoRA) with its model first.
        </div>
        <div className="hint">
          <b>For finding objects in pictures</b>, one ONNX file, such as from <code>yolo export format=onnx</code>. Other
          files with weights (<code>.pt</code>) can hold programs, and are not opened.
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
