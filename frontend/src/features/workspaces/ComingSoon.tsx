import { Icon } from '../../Icon'
import { WORKSPACES, type WorkspaceId } from '../../workspaces'

const PLANS: Partial<Record<WorkspaceId, { title: string; plan: string }>> = {
  detect: {
    title: 'Detection is not ready yet',
    plan: 'Here you will open pictures and see what your own model finds in them, each object with a frame and how certain the model is. It will work with models saved as ONNX files.',
  },
  code: {
    title: 'Coding is not ready yet',
    plan: 'Here a model will work on a project folder that you choose. It will ask you before it changes a file or runs a command.',
  },
}

/** Stands where a workspace will be, until it is built. */
export function ComingSoon({ workspace, onBack }: { workspace: WorkspaceId; onBack: () => void }) {
  const about = PLANS[workspace]
  const icon = WORKSPACES.find(w => w.id === workspace)?.icon
  return (
    <div className="empty">
      {icon && <span className="empty-icon"><Icon name={icon} size={30} /></span>}
      <h1>{about?.title}</h1>
      <p>{about?.plan}</p>
      <button className="btn btn-primary" onClick={onBack}>Back to the chat</button>
    </div>
  )
}
