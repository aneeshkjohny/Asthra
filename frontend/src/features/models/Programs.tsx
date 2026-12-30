import { useEffect, useState } from 'react'
import { api, type Program } from '../../api'
import { Icon } from '../../Icon'
import { fmtBytes } from '../../util'
import type { Downloads } from './useDownloads'

interface Props {
  arriving: Downloads
  onError: (message: string) => void
}

/** Programs that do not come with Asthra: what each is, and getting or removing it. */
export function Programs({ arriving, onError }: Props) {
  const [programs, setPrograms] = useState<Program[]>([])
  const [removing, setRemoving] = useState('') // asks first
  const coming = arriving.downloads.filter(d => d.state === 'running').map(d => d.name)

  const load = () => api.programs().then(setPrograms, () => {}) // without them, the rest can still be used
  useEffect(() => { void load() }, [coming.join()])

  async function change(work: Promise<void>) {
    setRemoving('')
    await work.catch(e => onError(`Error: ${e instanceof Error ? e.message : e}`))
    void load()
  }

  if (programs.length === 0) return null
  return (
    <section className="models-part" aria-label="Programs">
      <h3>Programs</h3>
      <p className="hint">Some kinds of models need a program that does not come with Asthra. It is always on this computer, and downloaded only if you want it.</p>
      {programs.map(p => (
        <div className="model-row" key={p.name}>
          <span className="model-row-text">
            <b>{p.name}</b>
            <span className="model-about">{p.does}. The Playground does not use it yet.</span>
            <span className="model-about">
              By <a href={p.page} target="_blank" rel="noreferrer">{p.maker}</a> · {p.licence} licence
              {p.installed ? ` · Installed: ${p.installed}` : p.size > 0 && ` · ${fmtBytes(p.size)} to download, ${fmtBytes(p.unpacked)} on the disk`}
            </span>
            {p.lacking && <span className="model-about bad">{p.lacking}</span>}
          </span>
          {coming.includes(p.name) ? <span className="model-state">On Its Way</span> : (
            <>
              {p.installed !== p.version && !p.lacking && removing !== p.name && (
                <button className="btn btn-primary" aria-label={`${p.installed ? 'Update' : 'Download'} ${p.name}`} onClick={() => change(arriving.startProgram(p.name))}>
                  {p.installed ? 'Update' : 'Download'}
                </button>
              )}
              {removing === p.name ? (
                <span className="skills-row-confirm">
                  <button className="btn btn-danger" onClick={() => change(api.removeProgram(p.name))}>Remove</button>
                  <button className="btn btn-ghost" autoFocus onClick={() => setRemoving('')}>Keep</button>
                </span>
              ) : p.installed && (
                <button className="skills-row-del" title="Remove" aria-label={`Remove ${p.name}`} onClick={() => setRemoving(p.name)}><Icon name="trash" size={16} /></button>
              )}
            </>
          )}
        </div>
      ))}
    </section>
  )
}
