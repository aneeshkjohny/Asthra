import { Icon } from '../../Icon'
import { WORKSPACES, type WorkspaceId } from '../../workspaces'

export function WorkspaceSwitch({ current, onSwitch }: { current: WorkspaceId; onSwitch: (id: WorkspaceId) => void }) {
  return (
    <div className="ws-switch" role="group" aria-label="Workspace">
      {WORKSPACES.map(w => (
        <button key={w.id} aria-label={w.name} aria-pressed={w.id === current}
          title={w.ready ? w.name : `${w.name} (Not Ready Yet)`} onClick={() => onSwitch(w.id)}>
          <Icon name={w.icon} size={19} />
        </button>
      ))}
    </div>
  )
}
