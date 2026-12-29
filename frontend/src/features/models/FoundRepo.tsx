import type { ReactNode } from 'react'
import type { Device, ModelVersion, RepoVersions } from '../../api'
import { describeModel, fmtBytes } from '../../util'
import { bestVersion, describeDevice, fit, memoryFor, parameterSize } from './models'

const count = new Intl.NumberFormat('en', { notation: 'compact' })

export const popularity = (m: Pick<RepoVersions, 'downloads' | 'likes'>) =>
  `${count.format(m.downloads)} downloads · ${count.format(m.likes)} likes`

export const describeFound = (m: Pick<RepoVersions, 'parameters' | 'capabilities'>) =>
  describeModel({ parameter_size: parameterSize(m.parameters), capabilities: m.capabilities })

interface Props {
  repo: RepoVersions
  device: Device | null
  offer: (name: string, title: string, about: string, size: number, first?: boolean, badge?: string) => ReactNode
  onSearch: (words: string) => void
}

/** A model on Hugging Face: what it can do, how it scored, and its versions with how they fit the computer. */
export function FoundRepo({ repo, device, offer, onSearch }: Props) {
  const best = bestVersion(repo.versions, device)
  const others = repo.versions.filter(v => v !== best)
  const version = (v: ModelVersion) =>
    offer(v.name, v.label, `${fmtBytes(v.size)} · needs about ${fmtBytes(memoryFor(v.size))} of memory`, v.size, v === best, v.balanced ? 'Good Balance' : v === best ? 'Best Fit Here' : '')

  return (
    <>
      <div className="model-repo">
        <b>{repo.id}</b>
        <a href={`https://huggingface.co/${repo.id}`} target="_blank" rel="noreferrer noopener">Open on Hugging Face</a>
      </div>
      <dl className="model-facts">
        <dt>Features</dt><dd>{describeFound(repo)}</dd>
        {repo.context > 0 && <><dt>Longest Text</dt><dd>Up to {count.format(repo.context)} tokens</dd></>}
        <dt>Popularity</dt><dd>{popularity(repo)}</dd>
        {repo.licence && <><dt>Licence</dt><dd>{repo.licence}</dd></>}
        {device && <><dt>Your Computer</dt><dd>{device.here ? describeDevice(device) : 'The models are on another computer, so Asthra cannot tell which of them fit.'}</dd></>}
      </dl>

      <h4>Scores</h4>
      {repo.scores.length === 0 ? <p className="hint">Nobody has published results on Hugging Face that Asthra knows.</p> : (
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
      {repo.restricted ? <p className="hint">Its publisher wants to be asked first. Do that on its page, then enter its name here with a version, such as <code>hf.co/{repo.id}:Q4_K_M</code>.</p>
        : !best ? (
          <>
            <p className="hint">Ollama cannot use the files of this model{repo.split > 0 && ', because each version is split into several files'}. Often somebody else offers one that works, as a GGUF file.</p>
            <button className="btn btn-ghost" onClick={() => onSearch(`${repo.id.split('/')[1]?.replace(/-GGUF$/i, '')} GGUF`)}>Search for Other Versions</button>
          </>
        ) : (
          <>
            {version(best)}
            {others.length > 0 && <details className="more"><summary>Other Versions ({others.length})</summary><div className="model-list">{others.map(v => version(v))}</div></details>}
            {fit(best.size, device) === 'no' && <p className="hint">None of its good versions fits your computer. A smaller model answers better than a version that was made very small.</p>}
            {device?.here && <p className="hint">A version is slow if it does not fit into the memory of the graphics, because the processor has to help then. These are estimates for chats of usual length.</p>}
          </>
        )}
    </>
  )
}
