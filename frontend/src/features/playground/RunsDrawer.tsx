import { useEffect, useRef, useState } from 'react'
import { api, type GoingTest, type TestRun } from '../../api'
import { Icon } from '../../Icon'
import { useDialog } from '../../useDialog'
import { DeleteItem, ItemMenu } from '../chat/ItemMenu'
import { byDay, taskOf, timeOf } from './tasks'

const TITLE = 'Earlier Runs'
const LATEST = 50 // the server lists no more

interface Props {
  runs: TestRun[] // the newest first
  current: string | null // the run on screen
  onOpen: (run: TestRun) => void
  onDelete: (id: string) => void
  onStop: (test: string) => void // one that still runs
  onEnded: () => void // one of those: there can be a new run
  onClose: () => void
}

/** The tests that go on without a page, asked for again and again. */
function useGoing(onEnded: () => void): GoingTest[] {
  const [going, setGoing] = useState<GoingTest[]>([])
  const ended = useRef(onEnded)
  ended.current = onEnded

  useEffect(() => {
    let before: string[] = []
    let gone = false
    const ask = () => api.goingTests().then(now => {
      if (gone) return
      const ids = now.map(t => t.id)
      if (before.some(id => !ids.includes(id))) ended.current()
      before = ids
      setGoing(now)
    }, () => {}) // the next time, perhaps
    void ask()
    const again = setInterval(ask, 1500)
    return () => { gone = true; clearInterval(again) }
  }, [])

  return going
}

/** The tests that were run earlier, in a drawer over the right side of the playground. */
export function RunsDrawer({ runs, current, onOpen, onDelete, onStop, onEnded, onClose }: Props) {
  const ref = useDialog<HTMLElement>()
  const going = useGoing(onEnded)

  useEffect(() => {
    // Before the menu of a run sees the key: while one is open, Escape is for that.
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.querySelector('.convmenu')) onClose() }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
  }, [onClose])

  return (
    <div className="overlay beside" onClick={e => e.target === e.currentTarget && onClose()}>
      <section className="drawer" ref={ref} tabIndex={-1} role="dialog" aria-modal="true" aria-label={TITLE}>
        <header>
          <h2>{TITLE}</h2>
          <button className="icon-btn" title="Close" aria-label="Close" onClick={onClose}><Icon name="close" /></button>
        </header>
        {runs.length + going.length === 0 ? (
          <div className="drawer-empty">
            <Icon name="history" size={26} />
            <b>No Runs Yet</b>
            <p>Each test is saved here once it is complete, with its input and its results.</p>
          </div>
        ) : (
          <div className="drawer-body">
            {going.length > 0 && (
              <div role="group" aria-label="Still Running">
                <h3>Still Running</h3>
                {going.map(t => (
                  <div key={t.id} className="conv-item run going">
                    <span className="run-icon"><span className="spinner" /></span>
                    <span className="title" title={t.title}><span>{t.title}</span><small>{taskOf(t.task).name} · {t.about}</small></span>
                    <button className="btn btn-ghost" aria-label={`Stop ${t.title}`} onClick={() => onStop(t.id)}>Stop</button>
                  </div>
                ))}
              </div>
            )}
            {byDay(runs).map(([day, ofDay]) => (
              <div key={day} role="group" aria-label={day}>
                <h3>{day}</h3>
                {ofDay.map(r => {
                  const { icon, name } = taskOf(r.task)
                  return (
                    <div key={r.id} className={`conv-item run ${r.id === current ? 'active' : ''}`} onClick={() => onOpen(r)}>
                      <span className="run-icon"><Icon name={icon} size={17} /></span>
                      <button className="title" title={r.title} aria-current={r.id === current ? 'true' : undefined}>
                        <span>{r.title}</span>
                        <small>{name} · {r.models.length > 1 ? `${r.models.length} Models` : r.models[0]}</small>
                      </button>
                      <time dateTime={r.created_at}>{timeOf(r.created_at)}</time>
                      <ItemMenu>{close => <DeleteItem label="Delete Run" onDelete={() => { onDelete(r.id); close() }} />}</ItemMenu>
                    </div>
                  )
                })}
              </div>
            ))}
            {runs.length >= LATEST && <p className="hint">These are the latest {LATEST}.</p>}
          </div>
        )}
      </section>
    </div>
  )
}
