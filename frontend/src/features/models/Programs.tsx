import { useEffect, useState } from 'react'
import { api, type Program } from '../../api'
import { fmtBytes } from '../../util'
import { Removal } from './Removal'
import type { Downloads } from './useDownloads'

interface Props {
  arriving: Downloads
  onChanged: () => void
  onError: (message: string) => void
}

/** What is known about a program beside its licence: where it is, or how large it would be. */
function state(p: Program): string {
  if (p.own) return ` · Your own build: ${p.own}`
  if (p.installed) return ` · Installed: ${p.installed}`
  return p.size > 0 ? ` · ${fmtBytes(p.size)} to download, ${fmtBytes(p.unpacked)} on the disk` : ''
}

/** Programs that do not come with Asthra: what each is, and getting or removing it. */
export function Programs({ arriving, onChanged, onError }: Props) {
  const [programs, setPrograms] = useState<Program[]>([])

  const load = () => api.programs().then(setPrograms, () => {}) // without them, the rest can still be used
  useEffect(() => { void load() }, [arriving.steps])

  async function change(work: Promise<void>) {
    await work.catch(e => onError(`Error: ${e instanceof Error ? e.message : e}`))
    void load()
    onChanged()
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
            <span className="model-about">{p.does}. The Playground makes no video yet.</span>
            <span className="model-about">By <a href={p.page} target="_blank" rel="noreferrer">{p.maker}</a> · {p.licence} licence{state(p)}</span>
            {p.lacking && <span className="model-about bad">{p.lacking}</span>}
          </span>
          {arriving.isComing(p.name) ? <span className="model-state">On Its Way</span> : (
            <>
              {p.installed !== p.version && !p.lacking && !p.own && (
                <button className="btn btn-primary" aria-label={`${p.installed ? 'Update' : 'Download'} ${p.name}`} onClick={() => change(arriving.start(api.installProgram(p.name)))}>
                  {p.installed ? 'Update' : 'Download'}
                </button>
              )}
              {p.installed && <Removal name={p.name} onRemove={() => change(api.removeProgram(p.name))} />}
            </>
          )}
        </div>
      ))}
    </section>
  )
}
