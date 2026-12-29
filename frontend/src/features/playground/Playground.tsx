import { useEffect, useRef, useState } from 'react'
import type { Model, TestRunDetails } from '../../api'
import { Icon } from '../../Icon'
import { ModelMenu } from '../chat/ModelMenu'
import { MakeView } from './MakeView'
import { describeTime, suitedTo, taskOf, type TaskId } from './tasks'
import { useRun, type Result } from './useRun'

const EXAMPLES = [
  'A tip calculator. It asks for the bill, the tip and the number of people, and shows what each person pays.',
  'A quiz with five questions about the planets, which counts the right answers.',
  'A to-do list where I can add tasks, tick them off and remove them.',
  'A clock that shows the time in London, New York and Tokyo.',
]
const NOTES: Record<string, string> = {
  length: 'The model ran out of room, so the end is missing.',
  repetition: 'Stopped: the model kept repeating itself.',
}

function Facts({ result }: { result?: Result }) {
  const { state, about, stats } = result ?? {}
  const speed = stats?.eval_count && stats.eval_duration_s ? Math.round(stats.eval_count / stats.eval_duration_s) : 0
  return (
    <span className="pg-facts" role="status">
      {state === 'failed' ? 'Failed' : state !== 'done' ? about : (
        <>{stats?.duration_s != null && describeTime(stats.duration_s)}{speed > 0 && <><i />{speed} tokens/s</>}</>
      )}
    </span>
  )
}

function Start({ onExample }: { onExample: (text: string) => void }) {
  return (
    <div className="empty">
      <span className="empty-icon"><Icon name="code" size={28} /></span>
      <h2>See What a Model Builds</h2>
      <p>Describe a small page. The model writes its code, and the page opens here for you to try.</p>
      <div className="suggestions">
        {EXAMPLES.map(example => (
          <button key={example} className="suggestion" onClick={() => onExample(example)}>{example}</button>
        ))}
      </div>
    </div>
  )
}

interface Props {
  task: TaskId
  hidden: boolean // and not removed: a test goes on, and what was typed stays
  models: Model[]
  preferred: string // the model of the chat, which is offered first
  reachable: boolean
  elsewhere: string // the other computer that the models are on
  opened: TestRunDetails | null // an earlier run, to be shown
  saved: string | null // the run on screen
  onSaved: (run: string | null) => void
  onError: (message: string) => void
  onRetry: () => void
  onAddModels: () => void
}

/** Where models are tested: the input on the left, and what they made of it on the right. */
export function Playground({
  task: id, hidden, models, preferred, reachable, elsewhere, opened, saved, onSaved, onError, onRetry, onAddModels,
}: Props) {
  const [text, setText] = useState('')
  const [temperature, setTemperature] = useState(0.2)
  const [picked, setPicked] = useState<string[]>([]) // one model, or two to compare
  const { results, running, missing, run, stop, show } = useRun(saved, onSaved)
  const stage = useRef<HTMLElement>(null)

  const task = taskOf(id)
  const suited = suitedTo(task, models)
  const first = (suited.find(m => m.name === preferred) ?? suited[0])?.name ?? ''
  const names = picked.length ? picked : [first]
  const other = suited.find(m => !names.includes(m.name))?.name
  const comparing = names.length > 1

  const input = { task: id, text, temperature }
  const left = missing(input, names)
  const installed = (name: string) => suited.some(m => m.name === name)
  const ready = !!text.trim() && names.every(installed) && reachable && !running
  const shown = names.map(name => results.find(r => r.model === name))
  const changed = shown.some(Boolean) && left.length === names.length && shown.every(r => r?.state !== 'stopped' && r?.state !== 'failed')

  useEffect(() => {
    if (!opened) return
    if (running) return onError('A test is running. Stop it, or wait until it is done.')
    setText(opened.input.text)
    setTemperature(opened.settings.temperature)
    setPicked([...new Set(opened.results.map(r => r.model))].slice(0, 2))
    show({ task: opened.task, ...opened.input, ...opened.settings }, opened)
    onSaved(opened.id)
  }, [opened])

  function start() {
    if (!ready) return
    setPicked(names) // from now on, another choice in the chat does not change it here
    void run(input, names)
    if (window.innerWidth <= 860) stage.current?.scrollIntoView() // there it is below the input
  }

  return (
    <div className="pg" hidden={hidden}>
      <section className="pg-setup" aria-label="Input and Settings">
        <h2>Input</h2>
        <div className="field">
          <label htmlFor="pg-text">What to Build</label>
          <textarea id="pg-text" rows={7} maxLength={200_000} value={text} placeholder="Describe a small page…"
            onChange={e => setText(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); start() } }} />
        </div>
        <h2>Settings</h2>
        <div className="field">
          <label htmlFor="pg-temperature">Creativity</label>
          <div className="slider-row">
            <input id="pg-temperature" type="range" min={0} max={2} step={0.1} value={temperature}
              onChange={e => setTemperature(parseFloat(e.target.value))} />
            <span className="slider-val">{temperature.toFixed(1)}</span>
          </div>
          <div className="hint">Low for code that works, high for more surprising pages (the temperature).</div>
        </div>
        <div className="pg-run">
          {changed && !running && <p className="hint">Run again to use what you changed.</p>}
          {elsewhere && <p className="hint">Models on {elsewhere}</p>}
          {running
            ? <button className="btn btn-ghost" onClick={stop}><Icon name="stop" size={16} />Stop</button>
            : (
              <button className="btn btn-primary" disabled={!ready} onClick={start} title="Run (Ctrl/⌘+Enter)">
                <Icon name="play" size={16} />{comparing && left.length !== 1 ? 'Run Both' : 'Run'}
              </button>
            )}
          <button className="btn btn-ghost" aria-pressed={comparing} disabled={running || (!comparing && !other)}
            title={comparing ? 'Show One Model' : 'Compare Two Models'}
            onClick={() => setPicked(comparing ? names.slice(0, 1) : [...names, other!])}>
            <Icon name="compare" size={16} />Compare
          </button>
        </div>
      </section>

      <section ref={stage} className="pg-stage" aria-label="Results">
        {!reachable && (
          <div className="runtime-banner" role="alert">
            <span>Can't reach Ollama{elsewhere && ` on ${elsewhere}`}, so nothing can be tested.</span>
            <button className="btn btn-ghost" onClick={onRetry}>Retry</button>
          </div>
        )}
        <div className={`pg-results ${comparing ? 'both' : ''}`}>
          {names.map((name, i) => {
            const result = shown[i]
            return (
              <article key={i} className="pg-result" aria-label={`Result of ${name || 'No Model'}`}>
                <header>
                  <ModelMenu models={suited.filter(m => m.name === name || !names.includes(m.name))} model={name}
                    reachable={reachable} icon={task.icon} disabled={running} onAdd={onAddModels}
                    onPick={m => setPicked(names.map((n, at) => (at === i ? m.name : n)))} />
                  <Facts result={result} />
                  {i > 0 && !running && (
                    <button className="icon-btn" title="Remove" aria-label={`Remove ${name}`} onClick={() => setPicked(names.slice(0, 1))}>
                      <Icon name="close" size={16} />
                    </button>
                  )}
                </header>
                {name && models.length > 0 && !installed(name) && <p className="pg-note">{name} is not installed, so it cannot be run again.</p>}
                {result?.state === 'failed' && <p className="pg-note" role="alert">{result.about}</p>}
                {result?.reason && NOTES[result.reason] && <p className="pg-note">{NOTES[result.reason]}</p>}
                <div className="pg-body">
                  {result
                    ? (result.state !== 'failed' || result.content) && <MakeView key={name} result={result} />
                    : shown.some(Boolean) || i > 0
                      ? <p className="pg-wait">Run the test to see what {name} makes of it.</p>
                      : <Start onExample={setText} />}
                </div>
              </article>
            )
          })}
        </div>
      </section>
    </div>
  )
}
