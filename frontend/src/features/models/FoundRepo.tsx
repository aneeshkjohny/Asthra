import type { ReactNode } from 'react'
import type { Device, Kept, ModelVersion, RepoVersions } from '../../api'
import { describeModel, fmtBytes } from '../../util'
import { bestVersion, describeDevice, fit, fitOfPictures, fitOfSpeech, memoryFor, memoryForSpeech, parameterSize, type Fit } from './models'

const count = new Intl.NumberFormat('en', { notation: 'compact' })

export const popularity = (m: Pick<RepoVersions, 'downloads' | 'likes'>) =>
  `${count.format(m.downloads)} downloads · ${count.format(m.likes)} likes`

export const describeFound = (m: Pick<RepoVersions, 'parameters' | 'capabilities'>) =>
  describeModel({ parameter_size: parameterSize(m.parameters), capabilities: m.capabilities })

/** Something that can be downloaded. */
export interface Offer {
  name: string
  title: string
  about: string
  how: Fit | null // it runs here
  first?: boolean
  badge?: string
  kept?: Kept // Asthra downloads it itself
}

interface Props {
  repo: RepoVersions
  device: Device | null
  lacking: string // why this computer cannot run such a model, if Asthra has to do it itself, or nothing
  offer: (offer: Offer) => ReactNode
  onSearch: (words: string) => void
}

/** Why a model for pictures or video cannot be downloaded. */
function whyNoPictures(repo: RepoVersions, lacking: string): string {
  if (lacking) return 'This computer cannot run models that make pictures or video: see Programs below.'
  if (repo.restricted) return 'Its publisher wants to be asked first. Asthra can only download models for pictures and video that are open to everyone.'
  if (repo.versions.length === 0) return 'There is no file here that is a whole model. Often somebody else offers one, as a GGUF or safetensors file.'
  return `Asthra does not know this kind of model yet. For pictures and video it can use ${repo.pictures?.known.join(', ')}, from any publisher.`
}

/** Why a model for speech cannot be downloaded. */
function whyNoSpeech(repo: RepoVersions, lacking: string): string {
  if (lacking) return lacking
  if (repo.restricted) return 'Its publisher wants to be asked first. Asthra can only download models for speech that are open to everyone.'
  return 'Asthra cannot use the files of this model. For speech, it can use Whisper models in ONNX files, from any publisher. Search for "whisper onnx".'
}

/** A model on Hugging Face: what it can do, how it scored, and its versions with how they fit the computer. */
export function FoundRepo({ repo, device, lacking, offer, onSearch }: Props) {
  const { pictures, speech } = repo
  const runs = (size: number) => (speech ? fitOfSpeech(size, device) : pictures ? fitOfPictures(size + pictures.room, device) : fit(size, device))
  const best = bestVersion(repo.versions, runs)
  const others = repo.versions.filter(v => v !== best)
  const version = (v: ModelVersion) => offer({
    name: v.name, title: v.label, how: runs(v.size), first: v === best, kept: speech ? 'speech' : pictures ? 'pictures' : undefined,
    about: pictures
      ? `${fmtBytes(v.size)}${pictures.besides ? ` and ${fmtBytes(pictures.besides)} for other files that it needs` : ''} · needs about ${fmtBytes(v.size + pictures.room)} of graphics memory`
      : `${fmtBytes(v.size)} · needs about ${fmtBytes(speech ? memoryForSpeech(v.size) : memoryFor(v.size))} of memory`,
    badge: v.balanced ? 'Good Balance' : v === best && repo.versions.length > 1 ? 'Best Fit Here' : '',
  })

  return (
    <>
      <div className="model-repo">
        <b>{repo.id}</b>
        <a href={`https://huggingface.co/${repo.id}`} target="_blank" rel="noreferrer noopener">Open on Hugging Face</a>
      </div>
      <dl className="model-facts">
        <dt>Features</dt><dd>{describeFound(repo)}</dd>
        {pictures?.kind && <><dt>Kind</dt><dd>{pictures.kind}</dd></>}
        {repo.context > 0 && <><dt>Longest Text</dt><dd>Up to {count.format(repo.context)} tokens</dd></>}
        <dt>Popularity</dt><dd>{popularity(repo)}</dd>
        {repo.licence && <><dt>Licence</dt><dd>{repo.licence}</dd></>}
        {device && <><dt>Your Computer</dt><dd>{device.here ? describeDevice(device) : 'The models are on another computer, so Asthra cannot tell which of them fit.'}</dd></>}
      </dl>

      {!pictures && !speech && <h4>Scores</h4>}
      {pictures || speech ? null : repo.scores.length === 0 ? <p className="hint">Nobody has published results on Hugging Face that Asthra knows.</p> : (
        <>
          <ul className="model-scores">
            {repo.scores.map(s => (
              <li key={s.name}>
                <span>{s.source ? <a href={s.source} target="_blank" rel="noreferrer noopener">{s.name}</a> : s.name}<small>{s.about}</small></span>
                <meter min={0} max={100} value={s.value} aria-label={s.name} />
                <b>{s.value}%</b>
              </li>
            ))}
          </ul>
          <p className="hint">Published for the original, {repo.scores_of}, and not checked by Asthra. The smaller a version, the less exact it is.</p>
        </>
      )}

      <h4>Versions</h4>
      {speech && (repo.restricted || lacking || !best) ? <p className="hint">{whyNoSpeech(repo, lacking)}</p>
        : pictures && (repo.restricted || lacking || !pictures.kind || !best) ? <p className="hint">{whyNoPictures(repo, lacking)}</p>
        : repo.restricted ? <p className="hint">Its publisher wants to be asked first. Do that on its page, then enter its name here with a version, such as <code>hf.co/{repo.id}:Q4_K_M</code>.</p>
        : !best ? (
          <>
            <p className="hint">Ollama cannot use the files of this model{repo.split > 0 && ', because each version is split into several files'}. Often somebody else offers one that works, as a GGUF file.</p>
            <button className="btn btn-ghost" onClick={() => onSearch(`${repo.id.split('/')[1]?.replace(/-GGUF$/i, '')} GGUF`)}>Search for Other Versions</button>
          </>
        ) : (
          <>
            {version(best)}
            {others.length > 0 && <details className="more"><summary>Other Versions ({others.length})</summary><div className="model-list">{others.map(v => version(v))}</div></details>}
            {runs(best.size) === 'no' && <p className="hint">None of its good versions fits your computer. {pictures ? 'Choose a smaller model.' : 'A smaller model answers better than a version that was made very small.'}</p>}
            {speech ? <p className="hint">Asthra downloads these files itself, and runs them on the processor.</p> : pictures ? <p className="hint">Asthra downloads these files itself.</p> : device?.here && <p className="hint">A version is slow if it does not fit into the memory of the graphics, because the processor has to help then. These are estimates for chats of usual length.</p>}
          </>
        )}
    </>
  )
}
