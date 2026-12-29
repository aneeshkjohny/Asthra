import { useState } from 'react'
import { api, type Model } from '../../api'
import { Icon } from '../../Icon'
import { describeModel, fmtBytes } from '../../util'
import { ModelServerSettings } from '../settings/ModelServerSettings'
import { AddModel } from './AddModel'
import { progress } from './models'
import type { Downloads } from './useDownloads'

interface Props {
  models: Model[]
  reachable: boolean
  elsewhere: string // the other computer that the models are on, if they are on one
  arriving: Downloads
  onChanged: () => void // other models, or another server
  onError: (message: string) => void
}

/** Everything about models: those on their way, adding one, those that are there, and the server they are on. */
export function ModelsSettings({ models, reachable, elsewhere, arriving, onChanged, onError }: Props) {
  const [removing, setRemoving] = useState<string | null>(null) // asks first
  const { downloads, upload } = arriving

  async function remove(name: string) {
    setRemoving(null)
    try {
      await api.removeModel(name)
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

      {reachable && <AddModel models={models} arriving={arriving} />}

      {reachable && (
        <section className="models-part" aria-label="Installed Models">
          <h3>Installed Models</h3>
          {models.length === 0 && <p className="hint">None yet.</p>}
          <div className="model-list">
            {models.map(m => (
              <div className="model-row" key={m.name}>
                <span className="model-row-text"><b>{m.name}</b><span className="model-about">{[m.size ? fmtBytes(m.size) : '', describeModel(m)].filter(Boolean).join(' · ')}</span></span>
                {removing === m.name ? (
                  <span className="skills-row-confirm">
                    <button className="btn btn-danger" onClick={() => remove(m.name)}>Remove</button>
                    <button className="btn btn-ghost" autoFocus onClick={() => setRemoving(null)}>Keep</button>
                  </span>
                ) : (
                  <button className="skills-row-del" title="Remove" aria-label={`Remove ${m.name}`} onClick={() => setRemoving(m.name)}><Icon name="trash" size={16} /></button>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      <details className="models-part more" open={!reachable || undefined}>
        <summary>Model Server<span className="model-state">{reachable ? elsewhere || 'This computer' : 'Not reachable'}</span></summary>
        <p className="hint">The Ollama that runs the models. All of the above is on its computer.</p>
        <ModelServerSettings onChanged={onChanged} />
      </details>
    </>
  )
}
