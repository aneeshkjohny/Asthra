import { Icon } from '../../Icon'
import { WORKSPACES, type WorkspaceId } from '../../workspaces'

export function WorkspaceSwitch({ current, onSwitch }: { current: WorkspaceId; onSwitch: (id: WorkspaceId) => void }) {
  return (
    <div className="ws-switch" role="group" aria-label="Workspace">
      {WORKSPACES.map(w => (
        <button key={w.id} aria-pressed={w.id === current} title={w.ready ? w.name : `${w.name} (not ready yet)`}
          onClick={() => onSwitch(w.id)}>
          <Icon name={w.icon} />
          <span>{w.name}</span>
        </button>
      ))}
    </div>
  )
}
