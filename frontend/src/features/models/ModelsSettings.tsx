import { useEffect, useState } from 'react'
import { api, type Kept, type Model, type OnnxModel, type PictureModels, type SpeechModels } from '../../api'
import { Icon } from '../../Icon'
import { describeModel, fmtBytes } from '../../util'
import { ModelServerSettings } from '../settings/ModelServerSettings'
import { AddModel } from './AddModel'
import { DescribeOnnx } from './DescribeOnnx'
import { KeptModels } from './KeptModels'
import { describeOnnx, isOnnx, progress } from './models'
import { Programs } from './Programs'
import type { Downloads } from './useDownloads'

interface Props {
  models: Model[] // of Ollama
  onnx: OnnxModel[]
  pictures: PictureModels
  speech: SpeechModels
  reachable: boolean
  elsewhere: string // the other computer that the models are on, if they are on one
  arriving: Downloads
  onChanged: () => void // other models, or another server
  onKept: () => void // those for pictures and speech: another part of one is there, or one is gone
  onError: (message: string) => void
}

/** Everything about models: those on their way, adding one, those that are there, and the server they are on. */
export function ModelsSettings({ models, onnx, pictures, speech, reachable, elsewhere, arriving, onChanged, onKept, onError }: Props) {
  const [removing, setRemoving] = useState<Model | null>(null) // asks first
  const [describing, setDescribing] = useState('') // the name of an ONNX model
  const { downloads, upload } = arriving

  useEffect(() => { onKept() }, [arriving.steps])

  /** Then shows what is there now, whether it worked or not. */
  async function changeKept(work: Promise<void>) {
    await work.catch(e => onError(`Error: ${e instanceof Error ? e.message : e}`))
    onKept()
  }

  const kept = (which: Kept) => ({
    isComing: arriving.isComing,
    onContinue: (name: string) => changeKept(arriving.start(api.installKept(which, name))),
    onRemove: (name: string) => changeKept(api.removeKept(which, name)),
  })

  async function remove(model: Model) {
    setRemoving(null)
    try {
      await (isOnnx(model) ? api.removeOnnxModel(model.name) : api.removeModel(model.name))
    } catch (e) {
      onError(`Error: ${e instanceof Error ? e.message : e}`)
    }
    onChanged()
  }

  const bar = (key: string, name: string, about: string, done: number, total: number, cancel: () => void) => (
    <div className="model-row" key={key}>
      <span className="model-row-text"><b>{name}</b><span className="model-about">{about}</span>
        <progress aria-label={name} value={total ? done : undefined} max={total || undefined} />
      </span>
      <button className="btn btn-ghost" aria-label={`Cancel ${name}`} onClick={cancel}>Cancel</button>
    </div>
  )

  return (
    <>
      {(upload || downloads.length > 0) && (
        <section className="models-part" aria-label="On Their Way">
          <h3>On Their Way</h3>
          {upload && bar('upload', upload.name, 'Reading the file. Keep this page open.', upload.done, upload.total, upload.cancel)}
          {downloads.map(d => d.state === 'running'
            ? bar(d.id, d.name, progress(d), d.done, d.total, () => arriving.drop(d.id))
            : (
              <div className="model-row" key={d.id} role="alert">
                <span className="model-row-text"><b>{d.name}</b><span className="model-about bad">{d.error}</span></span>
                <button className="icon-btn" title="Dismiss" aria-label={`Dismiss ${d.name}`} onClick={() => arriving.drop(d.id)}><Icon name="close" size={16} /></button>
              </div>
            ))}
          <p className="hint">You can close this window: downloads go on as long as Asthra runs.</p>
        </section>
      )}

      <AddModel models={models} pictures={pictures} speech={speech} reachable={reachable} arriving={arriving} onChanged={onChanged} />

      {(reachable || onnx.length + pictures.models.length + speech.models.length > 0) && (
        <section className="models-part" aria-label="Installed Models">
          <h3>Installed Models</h3>
          {models.length + onnx.length + pictures.models.length + speech.models.length === 0 && <p className="hint">None yet.</p>}
          <div className="model-list">
            {[...(reachable ? models : []), ...onnx].map(m => isOnnx(m) && describing === m.name ? (
              <DescribeOnnx key={`onnx ${m.name}`} model={m} onDone={() => { setDescribing(''); onChanged() }} />
            ) : (
              <div className="model-row" key={`${m.program} ${m.name}`}>
                <span className="model-row-text"><b>{m.name}</b><span className="model-about">{[m.size ? fmtBytes(m.size) : '', isOnnx(m) ? describeOnnx(m) : describeModel(m), isOnnx(m) && elsewhere && 'on this computer'].filter(Boolean).join(' · ')}</span></span>
                {isOnnx(m) && removing !== m && <button className="skills-row-del" title="Edit" aria-label={`Edit ${m.name}`} onClick={() => setDescribing(m.name)}><Icon name="edit" size={16} /></button>}
                {removing === m ? (
                  <span className="skills-row-confirm">
                    <button className="btn btn-danger" onClick={() => remove(m)}>Remove</button>
                    <button className="btn btn-ghost" autoFocus onClick={() => setRemoving(null)}>Keep</button>
                  </span>
                ) : (
                  <button className="skills-row-del" title="Remove" aria-label={`Remove ${m.name}`} onClick={() => setRemoving(m)}><Icon name="trash" size={16} /></button>
                )}
              </div>
            ))}
            <KeptModels models={pictures.models} about={m => `Makes ${m.makes} · ${m.kind}`} {...kept('pictures')} />
            <KeptModels models={speech.models} about={() => 'Transcribes speech · Whisper'} {...kept('speech')} />
          </div>
        </section>
      )}

      <Programs arriving={arriving} onChanged={onKept} onError={onError} />

      <details className="models-part more" open={!reachable || undefined}>
        <summary>Model Server<span className="model-state">{reachable ? elsewhere || 'This computer' : 'Not reachable'}</span></summary>
        <p className="hint">The Ollama that runs the models for chats and code, and keeps them on its computer. ONNX models, also those for speech, are always on this one.</p>
        <ModelServerSettings onChanged={onChanged} />
      </details>
    </>
  )
}
