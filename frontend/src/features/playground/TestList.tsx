import type { TestRun } from '../../api'
import { Icon } from '../../Icon'
import { DeleteItem, ItemMenu } from '../chat/ItemMenu'
import { describeWhen, taskOf, TASKS, type TaskId } from './tasks'

interface Props {
  task: TaskId
  runs: TestRun[]
  current: string | null // the run on screen
  onOpen: (task: TaskId) => void
  onOpenRun: (run: TestRun) => void
  onDeleteRun: (id: string) => void
}

/** The side of the playground: the kinds of tests, and the tests that were run earlier. */
export function TestList({ task, runs, current, onOpen, onOpenRun, onDeleteRun }: Props) {
  const groups = [...new Set(TASKS.map(t => t.group))]
  return (
    <nav className="conv-list" aria-label="Playground">
      {groups.map(group => (
        <div key={group} role="group" aria-label={group}>
          <div className="conv-group-label">{group}</div>
          {TASKS.filter(t => t.group === group).map(t => (
            <button key={t.id} className={`conv-item pg-task ${t.id === task ? 'active' : ''}`}
              aria-current={t.id === task ? 'page' : undefined} onClick={() => onOpen(t.id)}>
              <Icon name={t.icon} /><span className="title">{t.name}</span>
            </button>
          ))}
        </div>
      ))}
      <div role="group" aria-label="Earlier Runs">
        <div className="conv-group-label">Earlier Runs</div>
        {runs.length === 0 && <div className="conv-empty">None yet</div>}
        {runs.map(r => (
          <div key={r.id} className={`conv-item pg-old ${r.id === current ? 'active' : ''}`} title={r.title} onClick={() => onOpenRun(r)}>
            <Icon name={taskOf(r.task).icon} size={16} />
            <button className="title" aria-current={r.id === current ? 'true' : undefined}>
              {r.title}
              <small>{r.models.length > 1 ? `${r.models.length} Models` : r.models[0]} · {describeWhen(r.created_at)}</small>
            </button>
            <ItemMenu>{close => <DeleteItem label="Delete Run" onDelete={() => { onDeleteRun(r.id); close() }} />}</ItemMenu>
          </div>
        ))}
      </div>
    </nav>
  )
}
