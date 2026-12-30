import { useEffect, useState } from 'react'
import { api, type ReviewOptions } from '../../api'
import { KINDS, linesWrong } from './review'
import { NAMES } from './ReviewView'

const DEPTHS: Record<ReviewOptions['depth'], { name: string; about: string }> = {
  serious: { name: 'Worst Only', about: 'The worst problems, about three at most.' },
  normal: { name: 'Normal', about: 'What matters, and what the model is sure of.' },
  thorough: { name: 'Thorough', about: 'Line by line, and small things too.' },
}

interface Props {
  options: ReviewOptions
  code: string
  onChange: (options: ReviewOptions) => void
}

export function ReviewSettings({ options, code, onChange }: Props) {
  const { kinds, depth } = options
  const wrong = linesWrong(options, code)
  const line = (which: 'first_line' | 'last_line', name: string) => (
    <input type="number" min={1} aria-label={name} placeholder={name} aria-invalid={!!wrong} value={options[which] ?? ''}
      onChange={e => onChange({ ...options, [which]: e.target.value ? parseInt(e.target.value) : undefined })} />
  )
  return (
    <>
      <fieldset className="field">
        <legend>Look For</legend>
        <div className="choices">
          {KINDS.map(kind => (
            <label key={kind} className="choice">
              <input type="checkbox" checked={kinds.includes(kind)} disabled={kinds.length === 1 && kinds[0] === kind}
                onChange={e => onChange({ ...options, kinds: e.target.checked ? [...kinds, kind] : kinds.filter(k => k !== kind) })} />
              {kind === 'bug' ? 'Bugs' : NAMES[kind].name}
            </label>
          ))}
        </div>
      </fieldset>
      <fieldset className="field">
        <legend>Depth</legend>
        <div className="choices pg-depths">
          {(Object.keys(DEPTHS) as ReviewOptions['depth'][]).map(d => (
            <label key={d} className="choice">
              <input type="radio" name="depth" checked={depth === d} onChange={() => onChange({ ...options, depth: d })} />
              {DEPTHS[d].name}
            </label>
          ))}
        </div>
        <div className="hint">{DEPTHS[depth].about}</div>
      </fieldset>
      <fieldset className="field">
        <legend>Lines</legend>
        <div className="pg-lines">{line('first_line', 'First Line')}{line('last_line', 'Last Line')}</div>
        {wrong ? <div className="hint pg-wrong" role="alert">{wrong}</div>
          : <div className="hint">Leave them empty for the whole code. The model always reads all of it.</div>}
      </fieldset>
      <Instructions options={options} onChange={onChange} />
    </>
  )
}

/** What the model is told. The server puts it together, so it is asked for it. */
function Instructions({ options, onChange }: Omit<Props, 'code'>) {
  const [open, setOpen] = useState(false)
  const [told, setTold] = useState<{ usual: string; whole: string }>()
  const [failed, setFailed] = useState(false)
  const asked = JSON.stringify(options)
  const own = options.instructions !== undefined

  useEffect(() => {
    if (!open) return
    const connection = new AbortController()
    const wait = setTimeout(() => {
      api.reviewInstructions(JSON.parse(asked), connection.signal)
        .then(answer => { setTold(answer); setFailed(false) })
        .catch(() => { if (!connection.signal.aborted) setFailed(true) })
    }, told ? 300 : 0) // not for every letter that is typed
    return () => { clearTimeout(wait); connection.abort() }
  }, [open, asked])

  return (
    <details className="field pg-told" onToggle={e => { if (e.target === e.currentTarget) setOpen(e.currentTarget.open) }}>
      <summary>Instructions{own && ' '}{own && <span className="pg-changed">Changed</span>}</summary>
      <textarea aria-label="Instructions" rows={5} maxLength={10_000} disabled={!told && !own} value={options.instructions ?? told?.usual ?? ''}
        onChange={e => onChange({ ...options, instructions: e.target.value === told?.usual ? undefined : e.target.value })} />
      {own && <button className="btn btn-ghost" onClick={() => onChange({ ...options, instructions: undefined })}>Restore Original</button>}
      {failed ? <div className="hint pg-wrong" role="alert">The instructions could not be loaded. Is Asthra still running?</div>
        : <div className="hint">Asthra adds your choices from above, and the form of the answer.</div>}
      {told && <details><summary>Show the Whole Prompt</summary><pre tabIndex={0} aria-label="The Whole Prompt">{told.whole}</pre></details>}
    </details>
  )
}
