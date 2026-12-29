import { useRef, useState } from 'react'
import type { Model } from '../../api'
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

function Facts({ result }: { result: Result | null }) {
  const { state, about, stats } = result ?? {}
  const speed = stats && stats.eval_duration_s > 0 ? Math.round(stats.eval_count / stats.eval_duration_s) : 0
  return (
    <span className="pg-facts" role="status">
      {state === 'running' ? about : state === 'stopped' ? 'Stopped' : state === 'failed' ? 'Failed' : (
        <>{stats && describeTime(stats.duration_s)}{speed > 0 && <><i />{speed} tokens/s</>}</>
      )}
    </span>
  )
}

interface Props {
  task: TaskId
  hidden: boolean // and not removed: a test goes on, and what was typed stays
  models: Model[]
  preferred: string // the model of the chat, which is offered first
  reachable: boolean
  elsewhere: string // the other computer that the models are on
  onRetry: () => void
  onAddModels: () => void
}

/** Where a model is tested: the input on the left, and what the model made of it on the right. */
export function Playground({ task: id, hidden, models, preferred, reachable, elsewhere, onRetry, onAddModels }: Props) {
  const [text, setText] = useState('')
  const [temperature, setTemperature] = useState(0.2)
  const [picked, setPicked] = useState('')
  const [used, setUsed] = useState('') // the input that the result on screen was made from
  const { result, run, stop } = useRun()
  const stage = useRef<HTMLElement>(null)

  const task = taskOf(id)
  const suited = suitedTo(task, models)
  const model = picked || (suited.find(m => m.name === preferred) ?? suited[0])?.name || ''
  const input = { task: id, text, temperature }
  const running = result?.state === 'running'
  const ready = !!text.trim() && !!model && reachable && !running
  const shown = result?.model === model ? result : null

  function start() {
    if (!ready) return
    setPicked(model) // from now on, another choice in the chat does not change it here
    setUsed(JSON.stringify(input))
    void run(input, model)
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
          {shown && !running && used !== JSON.stringify(input) && <p className="hint">Run again to use what you changed.</p>}
          {elsewhere && <p className="hint">Models on {elsewhere}</p>}
          {running
            ? <button className="btn btn-ghost" onClick={stop}><Icon name="stop" size={16} />Stop</button>
            : <button className="btn btn-primary" disabled={!ready} onClick={start} title="Run (Ctrl/⌘+Enter)"><Icon name="play" size={16} />Run</button>}
        </div>
      </section>

      <section ref={stage} className="pg-stage" aria-label="Results">
        {!reachable && (
          <div className="runtime-banner" role="alert">
            <span>Can't reach Ollama{elsewhere && ` on ${elsewhere}`}, so nothing can be tested.</span>
            <button className="btn btn-ghost" onClick={onRetry}>Retry</button>
          </div>
        )}
        <article className="pg-result" aria-label={`Result of ${model || 'No Model'}`}>
          <header>
            <ModelMenu models={suited} model={model} reachable={reachable} icon={task.icon}
              onPick={m => setPicked(m.name)} onAdd={onAddModels} />
            <Facts result={shown} />
          </header>
          {shown?.state === 'failed' && <p className="pg-note" role="alert">{shown.about}</p>}
          {shown?.reason && NOTES[shown.reason] && <p className="pg-note">{NOTES[shown.reason]}</p>}
          <div className="pg-body">
            {shown ? (shown.state !== 'failed' || shown.content) && <MakeView result={shown} /> : (
              <div className="empty">
                <span className="empty-icon"><Icon name={task.icon} size={28} /></span>
                <h2>See What a Model Builds</h2>
                <p>Describe a small page. The model writes its code, and the page opens here for you to try.</p>
                <div className="suggestions">
                  {EXAMPLES.map(example => (
                    <button key={example} className="suggestion" onClick={() => setText(example)}>{example}</button>
                  ))}
                </div>
              </div>
            )}
          </div>
        </article>
      </section>
    </div>
  )
}
