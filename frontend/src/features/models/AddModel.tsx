import { useEffect, useState } from 'react'
import { api, type Device, type FoundModels, type Model, type PictureModels, type SpeechModels, type SuggestedModel } from '../../api'
import { Icon } from '../../Icon'
import { describeModel, fmtBytes } from '../../util'
import { FitBadge } from './FitBadge'
import { describeFound, FoundRepo, popularity, type Offer } from './FoundRepo'
import { OwnModel } from './OwnModel'
import { fit, makesPictures, sameModel, usualSize } from './models'
import type { Downloads } from './useDownloads'

const reason = (e: unknown) => (e instanceof Error ? e.message : String(e))

const ownTests = (passed: string) => passed && `passed ${passed} of Asthra’s own tests`

interface Props {
  models: Model[]
  pictures: PictureModels
  speech: SpeechModels
  reachable: boolean // without Ollama, only ONNX models can be added
  arriving: Downloads
  onChanged: () => void
}

/** Finding a model and having it downloaded, or adding one's own. */
export function AddModel({ models, pictures, speech, reachable, arriving, onChanged }: Props) {
  const [words, setWords] = useState('')
  const [found, setFound] = useState<FoundModels | null>(null)
  const [results, setResults] = useState<FoundModels | null>(null) // to go back to from one of them
  const [suggested, setSuggested] = useState<SuggestedModel[]>([])
  const [device, setDevice] = useState<Device | null>(null) // that the models of Ollama are on
  const [here, setHere] = useState<Device | null>(null) // this one, for the models that Asthra runs itself
  const [busy, setBusy] = useState(false)
  const [own, setOwn] = useState(false)
  const [problem, setProblem] = useState('')

  useEffect(() => {
    api.suggestedModels().then(setSuggested).catch(() => {})
    api.device().then(setDevice).catch(() => {})
    api.device(true).then(setHere).catch(() => {})
  }, [])

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setProblem('')
    try {
      await action()
    } catch (e) {
      setProblem(reason(e))
    } finally {
      setBusy(false)
    }
  }

  const find = (text: string) => run(async () => { setResults(null); setFound(null); setFound(await api.findModels(text)) })
  const open = (id: string) => run(async () => { const repo = await api.findModels(`hf.co/${id}`); setResults(found); setFound(repo) })
  const has = (name: string) => models.some(m => sameModel(m.name, name)) || [...pictures.models, ...speech.models].some(m => m.installed && sameModel(m.name, name))
  const coming = (name: string) => arriving.downloads.some(d => d.state === 'running' && sameModel(d.name, name))

  /** One thing to download: what it is, and the button or why there is none. */
  function offer({ name, title, about, how, first, badge, kept }: Offer) {
    return (
      <div className="model-row" key={name}>
        <span className="model-row-text"><b>{title}</b> {badge && <span className="badge">{badge}</span>}<FitBadge how={how} /><span className="model-about">{about}</span></span>
        {has(name) ? <span className="model-state"><Icon name="check" size={16} />Installed</span>
          : coming(name) ? <span className="model-state">Downloading…</span>
            : <button className={`btn ${first ? 'btn-primary' : 'btn-ghost'}`} disabled={busy} aria-label={`Download ${title}`}
              onClick={() => run(() => arriving.start(kept ? api.installKept(kept, name) : api.download(name)))}><Icon name="download" size={16} />Download</button>}
      </div>
    )
  }

  const named = found?.named
  const offers = suggested.filter(s => !has(s.name))
  const ownModel = own ? <OwnModel arriving={arriving} onChanged={onChanged} onClose={() => setOwn(false)} />
    : <button className="btn btn-ghost own-model" disabled={!!arriving.upload} onClick={() => setOwn(true)}><Icon name="plus" size={16} />Add Your Own Model…</button>
  if (!reachable) return (
    <section className="models-part" aria-label="Add a Model">
      <h3>Add a Model</h3>
      <p className="hint">Ollama is not reachable. Until it is, only ONNX models can be added.</p>
      {ownModel}
    </section>
  )
  return (
    <section className="models-part" aria-label="Add a Model">
      <h3>Add a Model</h3>
      <form className="model-find" onSubmit={e => { e.preventDefault(); if (words.trim() && !busy) void find(words) }}>
        <input type="text" aria-label="Find a Model" autoComplete="off" spellCheck={false} value={words}
          placeholder="Search Hugging Face, or paste a link" onChange={e => { setWords(e.target.value); if (!e.target.value) setFound(null) }} />
        <button type="submit" className="btn btn-primary" disabled={!words.trim() || busy}><Icon name="search" size={16} />Search</button>
      </form>
      <p className="hint">Only what you search for is sent to Hugging Face. From the Ollama library, enter a name with its version, such as <code>gemma4:12b</code>.</p>
      <div className={`form-note ${problem ? 'bad' : ''}`} role="status">{busy ? 'One moment…' : problem}</div>

      {named && offer({
        name: named.name, title: named.name, how: fit(named.size, device), first: true,
        about: named.name.startsWith('hf.co/')
          ? 'Not public. It works if your account on Hugging Face has the key of your Ollama.'
          : ['From the Ollama library', named.size > 0 && fmtBytes(named.size), describeModel(named), ownTests(named.tests)].filter(Boolean).join(' · '),
      })}
      {results && <button className="btn btn-ghost" onClick={() => { setFound(results); setResults(null) }}>Back to the Results</button>}
      {found?.repo && <FoundRepo repo={found.repo} device={found.repo.pictures || found.repo.speech ? here : device} lacking={found.repo.speech ? speech.lacking : pictures.lacking} offer={offer} onSearch={text => { setWords(text); void find(text) }} />}
      {found && !named && !found.repo && (found.models.length === 0
        ? <p className="hint">Nothing found that Asthra can use. Try fewer words.</p>
        : (
          <div className="model-list">
            {found.models.map(m => (
              <button className="model-row pick" key={m.id} disabled={busy} onClick={() => open(m.id)}>
                <span className="model-row-text"><b>{m.id}</b> {!makesPictures(m) && m.parameters > 0 && <FitBadge how={fit(usualSize(m.parameters), device)} />}
                  <span className="model-about">{describeFound(m)}</span>
                  <span className="model-about">{popularity(m)}{m.restricted && ' · its publisher wants to be asked first'}</span></span>
                <Icon name="right" size={16} />
              </button>
            ))}
          </div>
        ))}
      {!found && offers.length > 0 && (
        <>
          <h4>Tried With Asthra</h4>
          <div className="model-list">{offers.map(s => offer({
            name: s.name, title: s.name, how: fit(s.gb * 1024 ** 3, device),
            about: [`About ${s.gb} GB`, describeModel({ parameter_size: '', capabilities: s.capabilities }), ownTests(s.tests)].filter(Boolean).join(' · '),
          }))}</div>
        </>
      )}

      {ownModel}
    </section>
  )
}
