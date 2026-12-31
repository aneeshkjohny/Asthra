import { useEffect, useMemo, useRef, useState } from 'react'
import type { DrawOptions, FilmOptions, HearOptions, Model, RunInput, TestRunDetails } from '../../api'
import { Icon } from '../../Icon'
import { Markdown } from '../chat/Markdown'
import { ModelMenu } from '../chat/ModelMenu'
import { CodeBar, CodeInput, type Code } from './CodeInput'
import { DepthView } from './DepthView'
import { newSeed, usualSteps } from './draw'
import { DrawSettings } from './DrawSettings'
import { DrawView } from './DrawView'
import { FilmSettings, HowLong } from './FilmSettings'
import { FilmView } from './FilmView'
import { heardIn, languageName, unlikeIn } from './heard'
import { HearSettings } from './HearSettings'
import { HeardView } from './HeardView'
import { MakeView } from './MakeView'
import { ObjectsView } from './ObjectsView'
import { coloursFor, seenIn } from './objects'
import { PictureField } from './PictureField'
import { inOrder, linesWrong, USUAL } from './review'
import { ReviewSettings } from './ReviewSettings'
import { ReviewView } from './ReviewView'
import { SoundField } from './SoundField'
import { SoundPlayer } from './SoundPlayer'
import { describeTime, suitedTo, taskOf, type Task, type TaskId } from './tasks'
import { useRun, type Result } from './useRun'

const NOTES: Record<string, string> = {
  length: 'The model ran out of room, so the end is missing.',
  repetition: 'Stopped: the model kept repeating itself.',
}

/** "14× as fast as speech" */
const speedOf = (sound: number, took: number) => `${(sound / took).toFixed(sound < 10 * took ? 1 : 0)}× as fast as speech`

function Facts({ result }: { result?: Result }) {
  const { state, about, stats } = result ?? {}
  const speed = stats?.eval_count && stats.eval_duration_s ? Math.round(stats.eval_count / stats.eval_duration_s) : 0
  return (
    <span className="pg-facts" role="status">
      {state === 'failed' ? 'Failed' : state !== 'done' ? about : (
        <>{stats?.picture_s != null ? `${Math.round(stats.picture_s * 1000)} ms for a picture` : stats?.duration_s != null && describeTime(stats.duration_s)}{speed > 0 && <><i />{speed} tokens/s</>}{stats?.steps && <><i />{stats.steps} steps</>}{stats?.cooling_s != null && <><i />{describeTime(stats.cooling_s)} to cool down</>}{stats?.sound_s && stats.duration_s ? <><i />{speedOf(stats.sound_s, stats.duration_s)}</> : null}{stats?.language && <><i />{languageName(stats.language)}</>}</>
      )}
    </span>
  )
}

function Start({ task: { icon, start }, lacking, installed, onExample, onAddModels }: {
  task: Task; lacking: string; installed: boolean; onExample: (text: string) => void; onAddModels: () => void
}) {
  return (
    <div className="empty">
      <span className="empty-icon"><Icon name={icon} size={28} /></span>
      <h2>{start.title}</h2>
      <p>{lacking || start.about}</p>
      {!lacking ? start.examples.length > 0 && (
        <div className="suggestions">
          {start.examples.map(({ name, text }) => (
            <button key={name} className="suggestion" onClick={() => onExample(text)}>{name}</button>
          ))}
        </div>
      ) : <button className="btn btn-primary" onClick={onAddModels}><Icon name={installed ? 'settings' : 'plus'} size={16} />{installed ? 'Open Settings…' : 'Add Models…'}</button>}
    </div>
  )
}

/** What a model wrote about the input, in the form that suits the kind of test. */
function Made({ from, result }: { from: RunInput; result: Result }) {
  if (from.task === 'make') return <MakeView result={result} />
  if (from.task === 'draw') return <DrawView result={result} description={from.text} shape={from.draw?.shape} />
  if (from.task === 'film') return <FilmView result={result} description={from.text} shape={from.film?.shape} />
  if (from.task === 'review') return <ReviewView result={result} code={from.text} kinds={from.review?.kinds} />
  if (result.state === 'done' && !result.content.trim()) return <p className="pg-note">The model gave no answer.</p>
  return <Markdown text={result.content} streaming={result.state === 'running' && !!result.content} />
}

interface Props {
  task: TaskId
  hidden: boolean // and not removed: a test goes on, and what was typed stays
  models: Model[]
  preferred: string // the model of the chat, which is offered first
  reachable: boolean
  elsewhere: string // the other computer that the models are on
  obstacle?: string // why its models cannot be used, though there are some
  opened: TestRunDetails | null // an earlier run, to be shown
  saved: string | null // the run on screen
  onSaved: (run: string | null) => void
  onError: (message: string) => void
  onRetry: () => void
  onAddModels: () => void
}

/** Where models are tested: the input on the left, and what they made of it on the right. Code is on the right from the start. */
export function Playground({
  task: id, hidden, models, preferred, reachable, elsewhere, obstacle = '', opened, saved, onSaved, onError, onRetry, onAddModels,
}: Props) {
  const [{ text, file }, setCode] = useState<Code>({ text: '' })
  const setText = (text: string) => setCode({ text })
  const [writing, setWriting] = useState(id === 'review') // code is written where its comments appear
  const [pictures, setPictures] = useState<string[]>([]) // one, except for finding objects
  const [sound, setSound] = useState<string>()
  const [hear, setHear] = useState<HearOptions>({})
  const [times, setTimes] = useState(true) // beside the sentences
  const [at, setAt] = useState(0) // where the sound of the results is, in tenths of a second
  const [jump, setJump] = useState<{ to: number }>() // a sentence that is to be played
  const [certainty, setCertainty] = useState(50) // percent
  const [strength, setStrength] = useState(50) // of the colours, in percent
  const [line, setLine] = useState(50) // between a picture and its depth, in percent
  const [unwanted, setUnwanted] = useState<string[]>([]) // kinds of objects that are hidden
  const [temperature, setTemperature] = useState(0.2)
  const [review, setReview] = useState(USUAL)
  const [draw, setDraw] = useState<DrawOptions>(() => ({ shape: 'square', count: 1, seed: newSeed() }))
  const [film, setFilm] = useState<FilmOptions>(() => ({ shape: 'landscape', seconds: 2, seed: newSeed() }))
  const [picked, setPicked] = useState<string[]>([]) // one model, or two to compare
  const { results, madeFrom, running, missing, run, stop, show } = useRun(saved, onSaved)
  const stage = useRef<HTMLElement>(null)

  const task = taskOf(id)
  const inObjects = id === 'detect' || id === 'outline'
  const suited = suitedTo(task, models)
  const first = (suited.find(m => m.name === preferred) ?? suited[0])?.name ?? ''
  const names = picked.length ? picked : [first]
  const other = suited.find(m => !names.includes(m.name))?.name
  const comparing = names.length > 1
  const possible = suited.length > 0 || (!models.length && !task.finds && !task.draws && !task.hears)
  const lacking = possible ? obstacle : task.lacking

  const input: RunInput = {
    task: id, text, temperature,
    ...(id === 'review' && { file, review }), ...(id === 'picture' && { picture: pictures[0] }), ...(task.finds && { pictures }), ...(id === 'draw' && { draw }), ...(id === 'film' && { film }), ...(task.hears && { sound, hear }),
  }
  const left = missing(input, names)
  const chosen = names.flatMap(name => models.find(m => m.name === name) ?? [])
  const installed = (name: string) => suited.some(m => m.name === name)
  const complete = task.finds ? pictures.length > 0 : task.hears ? !!sound
    : !!text.trim() && (id !== 'picture' || pictures.length > 0) && (id !== 'review' || !linesWrong(review, text))
  const ready = complete && names.every(installed) && reachable && !obstacle && !running
  const shown = names.map(name => results.find(r => r.model === name))
  const editing = id === 'review' && possible && (writing || !shown.some(Boolean))
  const changed = shown.some(Boolean) && left.length === names.length && shown.every(r => r?.state !== 'stopped' && r?.state !== 'failed')
  const pictured = shown.some(Boolean) ? madeFrom?.picture : input.picture // the one that the answers are about
  const seen = useMemo(() => (inObjects ? results.map(r => seenIn(r.content)) : []), [results])
  const colour = useMemo(() => coloursFor(seen), [seen])
  const both = task.hears && comparing && shown.every(r => r?.state === 'done') ? shown.map(r => r!.content) : null
  const unlike = useMemo(() => (both ? unlikeIn(heardIn(both[0]!), heardIn(both[1]!)) : null), [both?.[0], both?.[1]])
  const items = seen.flat().flatMap(s => s.items)
  const certain = !items.length || items.some(item => item.score != null) // or there are only kinds, with their share

  useEffect(() => {
    if (!opened) return
    if (running) return onError('A test is running. Stop it, or wait until it is done.')
    setCode(opened.input)
    setWriting(false)
    setPictures(opened.input.pictures ?? [opened.input.picture ?? []].flat())
    setTemperature(opened.settings.temperature)
    setReview(inOrder(opened.settings.review))
    if (opened.settings.draw) setDraw(opened.settings.draw)
    if (opened.settings.film) setFilm(opened.settings.film)
    setSound(opened.input.sound)
    if (opened.settings.hear) setHear(opened.settings.hear)
    setPicked([...new Set(opened.results.map(r => r.model))].slice(0, 2))
    show({ task: opened.task, ...opened.input, ...opened.settings }, opened)
    onSaved(opened.id)
  }, [opened])

  function start() {
    if (!ready) return
    setWriting(false)
    setPicked(names) // from now on, another choice in the chat does not change it here
    const seed = newSeed() // the same one would give the same picture or video
    if (id === 'draw' && !left.length) {
      setDraw({ ...draw, seed })
      void run({ ...input, draw: { ...draw, seed } }, names)
    } else if (id === 'film' && !left.length) {
      setFilm({ ...film, seed })
      void run({ ...input, film: { ...film, seed } }, names)
    } else void run(input, names)
    if (window.innerWidth <= 860) stage.current?.scrollIntoView() // there it is below the input
  }

  function playBoth() {
    for (const video of stage.current?.querySelectorAll('video') ?? []) {
      video.currentTime = 0
      void video.play().catch(() => {}) // it cannot be played, which the view says
    }
  }

  return (
    <div className={`pg ${id === 'review' ? 'pg-code-first' : ''}`} hidden={hidden}>
      <section className="pg-setup" aria-label={id === 'review' ? 'Settings' : 'Input and Settings'}>
        {id !== 'review' && (
          <>
            <h2>Input</h2>
            {!!(id === 'picture' || task.finds) && <PictureField pictures={pictures} several={task.finds} onPick={setPictures} onError={onError} />}
            {task.hears && <SoundField sound={sound} hidden={hidden} onPick={setSound} onError={onError} />}
            {task.input && <div className="field">
              <label htmlFor={`pg-text-${id}`}>{task.input}</label>
              <textarea id={`pg-text-${id}`} rows={7} maxLength={200_000} value={text} placeholder={task.placeholder}
                onChange={e => setText(e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); start() } }} />
            </div>}
          </>
        )}
        {id !== 'depth' && <h2>Settings</h2>}
        {id === 'review' && <ReviewSettings options={review} code={text} onChange={setReview} />}
        {id === 'draw' && <DrawSettings options={draw} usual={usualSteps(chosen)} onChange={setDraw} />}
        {id === 'film' && <FilmSettings options={film} models={chosen} onChange={setFilm} />}
        {task.hears && <HearSettings options={hear} times={times} onChange={setHear} onTimes={setTimes} />}
        {inObjects && (
          <div className="field">
            <label htmlFor={`pg-certainty-${id}`}>Minimum Certainty</label>
            <div className="slider-row">
              <input id={`pg-certainty-${id}`} type="range" min={5} max={95} disabled={!certain} value={certainty} onChange={e => setCertainty(parseInt(e.target.value))} />
              <span className="slider-val">{certainty}%</span>
            </div>
            <div className="hint">
              {certain ? 'Objects that the model is less certain of are not shown. This changes the result at once.'
                : 'Not for this result: the model says what each point of the picture is, but not how certain it is.'}
            </div>
          </div>
        )}
        {id === 'outline' && (
          <div className="field">
            <label htmlFor="pg-strength">Strength of the Colours</label>
            <div className="slider-row">
              <input id="pg-strength" type="range" min={10} max={100} value={strength} onChange={e => setStrength(parseInt(e.target.value))} />
              <span className="slider-val">{strength}%</span>
            </div>
            <div className="hint">With less, there is more to see of the picture.</div>
          </div>
        )}
        {task.creativity && <div className="field">
          <label htmlFor={`pg-temperature-${id}`}>Creativity</label>
          <div className="slider-row">
            <input id={`pg-temperature-${id}`} type="range" min={0} max={2} step={0.1} value={temperature}
              onChange={e => setTemperature(parseFloat(e.target.value))} />
            <span className="slider-val">{temperature.toFixed(1)}</span>
          </div>
          <div className="hint">{task.creativity}</div>
        </div>}
        <div className="pg-run">
          {changed && !running && <p className="hint">Run again to use what you changed.</p>}
          {running && task.draws && <p className="hint">You can close this page. The result will be under Earlier Runs.</p>}
          {id === 'film' && !running && <HowLong options={film} models={chosen.filter(m => !left.length || left.includes(m.name))} saved={saved} />}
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
        {id === 'review' && possible && (
          <CodeBar code={editing || !madeFrom ? { text, file } : madeFrom} disabled={running} onError={onError}
            onOpen={code => { setCode(code); setWriting(true) }}>
            {shown.some(Boolean) && (editing
              ? <button className="btn btn-ghost" onClick={() => setWriting(false)}><Icon name="review" size={16} />Show Comments</button>
              : <button className="btn btn-ghost" disabled={running} onClick={() => setWriting(true)}><Icon name="edit" size={16} />Edit Code</button>)}
          </CodeBar>
        )}
        {id === 'film' && comparing && shown.every(r => r?.state === 'done') && (
          <div className="fi-both"><button className="btn btn-ghost" onClick={playBoth}><Icon name="play" size={16} />Play Both</button></div>
        )}
        {task.hears && madeFrom?.sound && shown.some(Boolean) && (
          <div className="he-player" role="group" aria-label="Sound of the Results">
            <SoundPlayer key={madeFrom.sound} sound={madeFrom.sound} jump={jump} onAt={seconds => setAt(Math.floor(seconds * 10))} />
          </div>
        )}
        <div className={`pg-results ${comparing ? 'both' : ''} ${pictured ? 'pictured' : ''} ${editing ? 'writing' : ''}`}>
          {pictured && <img className="pg-picture" src={`/api/uploads/${pictured}`} alt="What the question is about" />}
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
                {!editing && (
                  <>
                    {result?.state === 'failed' && <p className="pg-note" role="alert">{result.about}</p>}
                    {result?.reason && NOTES[result.reason] && <p className="pg-note">{NOTES[result.reason]}</p>}
                    <div className="pg-body">
                      {result && madeFrom
                        ? (result.state !== 'failed' || result.content) && (id === 'depth'
                          ? <DepthView key={name} pictures={madeFrom.pictures ?? []} content={result.content} line={line} onLine={setLine} />
                          : inObjects ? <ObjectsView key={name} pictures={madeFrom.pictures ?? []} content={result.content} atLeast={certainty} strength={strength / 100}
                              colour={colour} hidden={unwanted} onHide={setUnwanted} />
                          : task.hears ? <HeardView key={name} content={result.content} running={result.state === 'running' || result.state === 'waiting'} at={at / 10} times={times}
                              unlike={unlike?.[i]} onPlay={to => setJump({ to })} />
                          : <Made key={name} from={madeFrom} result={result} />)
                        : shown.some(Boolean) || i > 0
                          ? <p className="pg-wait">Run the test to see what {name} makes of it.</p>
                          : <Start task={task} lacking={lacking} installed={possible} onExample={setText} onAddModels={onAddModels} />}
                    </div>
                  </>
                )}
              </article>
            )
          })}
          {editing && (
            <CodeInput label={task.input!} code={{ text, file }} focused={shown.some(Boolean)} placeholder={task.placeholder!} start={task.start}
              onChange={setCode} onOpen={setCode} onRun={start} onError={onError} />
          )}
        </div>
      </section>
    </div>
  )
}
