import { useEffect } from 'react'
import type { TestRun } from '../../api'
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
  onClose: () => void
}

/** The tests that were run earlier, in a drawer over the right side of the playground. */
export function RunsDrawer({ runs, current, onOpen, onDelete, onClose }: Props) {
  const ref = useDialog<HTMLElement>()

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
        {runs.length === 0 ? (
          <div className="drawer-empty">
            <Icon name="history" size={26} />
            <b>No Runs Yet</b>
            <p>Each test is saved here once it is complete, with its input and its results.</p>
          </div>
        ) : (
          <div className="drawer-body">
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
