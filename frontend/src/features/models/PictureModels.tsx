import { useEffect, useState } from 'react'
import { api, type Device, type PictureModel } from '../../api'
import { fmtBytes } from '../../util'
import { FitBadge } from './FitBadge'
import { fitOfPictures, whatIsMissing } from './models'
import { Removal } from './Removal'
import type { Downloads } from './useDownloads'

interface Props {
  arriving: Downloads
  onError: (message: string) => void
}

/** The models for pictures and video that were tried with Asthra. Each is a set of files that fit together. */
export function PictureModels({ arriving, onError }: Props) {
  const [models, setModels] = useState<PictureModel[]>([])
  const [lacking, setLacking] = useState('')
  const [device, setDevice] = useState<Device | null>(null)

  const load = () => api.pictureModels().then(now => { setModels(now.models); setLacking(now.lacking) }, () => {})
  useEffect(() => { void load() }, [arriving.steps])
  useEffect(() => { api.device(true).then(setDevice, () => {}) }, [])

  async function change(work: Promise<void>) {
    await work.catch(e => onError(`Error: ${e instanceof Error ? e.message : e}`))
    void load()
  }

  if (models.length === 0) return null
  return (
    <section className="models-part" aria-label="Pictures and Video">
      <h3>Pictures and Video</h3>
      <p className="hint">
        {lacking ? 'This computer cannot run these models: see Programs below.' : 'These models make pictures or video from a description. They run on this computer, with the program below.'} The Playground does not use them yet.
      </p>
      <div className="model-list">
        {models.map(m => {
          const begun = m.removable > 0 && !m.installed
          return (
            <div className="model-row" key={m.name}>
              <span className="model-row-text">
                <b>{m.name}</b> {!lacking && <FitBadge how={fitOfPictures(m.memory, device)} />}
                <span className="model-about">Makes {m.makes} · by <a href={m.page} target="_blank" rel="noreferrer">{m.maker}</a> · {m.licence} licence</span>
                <span className="model-about">{whatIsMissing(m)} · needs {fmtBytes(m.memory)} of graphics memory</span>
              </span>
              {arriving.isComing(m.name) ? <span className="model-state">On Its Way</span> : (
                <>
                  {!m.installed && !lacking && (
                    <button className="btn btn-primary" aria-label={`${begun ? 'Continue' : 'Download'} ${m.name}`} onClick={() => change(arriving.start(api.installPictureModel(m.name)))}>
                      {begun ? 'Continue' : 'Download'}
                    </button>
                  )}
                  {(m.installed || begun) && <Removal name={m.name} onRemove={() => change(api.removePictureModel(m.name))} />}
                </>
              )}
            </div>
          )
        })}
      </div>
    </section>
  )
}
