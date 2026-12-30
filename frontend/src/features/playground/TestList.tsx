import { Icon } from '../../Icon'
import { TASKS, type TaskId } from './tasks'

/** The side of the playground: the kinds of tests. */
export function TestList({ task, onOpen }: { task: TaskId; onOpen: (task: TaskId) => void }) {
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
    </nav>
  )
}
