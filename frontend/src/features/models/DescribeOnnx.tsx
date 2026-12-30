import { useState } from 'react'
import { api, type OnnxModel } from '../../api'
import { ONNX_USES, namesIn } from './models'

interface Props {
  model: OnnxModel
  added?: boolean // just now: what is known about it is a guess
  onDone: () => void
}

/** What an ONNX model does. Its file does not say so: Asthra guesses, and the person corrects it. */
export function DescribeOnnx({ model, added = false, onDone }: Props) {
  const [does, setDoes] = useState(model.capabilities[0] ?? '')
  const [text, setText] = useState(model.names.join('\n'))
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)
  const names = namesIn(text)

  async function save() {
    setBusy(true)
    try {
      await api.describeOnnxModel(model.name, does, names)
      onDone()
    } catch (e) {
      setProblem(e instanceof Error ? e.message : String(e))
      setBusy(false)
    }
  }

  return (
    <form className="confirm-box own-model" aria-label={`About ${model.name}`} onSubmit={e => { e.preventDefault(); void save() }}>
      <div className="field">
        <label htmlFor="onnx-does">What {model.name} Does</label>
        <select id="onnx-does" autoFocus value={does} onChange={e => setDoes(e.target.value)}>
          {!does && <option value="">Choose…</option>}
          {ONNX_USES.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
        </select>
        {added && <div className="hint">{does ? 'The model was added. This is a guess from its file: change it if it is wrong.' : 'The model was added. Its file does not say what it does.'}</div>}
      </div>
      {does !== 'depth' && (
        <div className="field">
          <label htmlFor="onnx-names">Names of the Objects</label>
          <textarea id="onnx-names" rows={6} spellCheck={false} value={text} onChange={e => setText(e.target.value)} />
          <div className="hint">
            One on each line, in the order of the training.
            {model.kinds > 0 && ` The model knows ${model.kinds} kind${model.kinds === 1 ? '' : 's'} of objects, and there ${names.length === 1 ? 'is 1 name' : `are ${names.length} names`}.`}
            {model.assumed && ' The file has no names. These are from the COCO list, which most models with 80 kinds use: check them.'}
          </div>
        </div>
      )}
      <div className="form-note bad" role="alert">{problem}</div>
      <div className="modal-actions">
        <button type="button" className="btn btn-ghost" onClick={onDone}>{added ? 'Later' : 'Cancel'}</button>
        <button type="submit" className="btn btn-primary" disabled={!does || busy}>Save</button>
      </div>
    </form>
  )
}
