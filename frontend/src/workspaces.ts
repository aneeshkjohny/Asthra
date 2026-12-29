import type { Model } from './api'
import type { IconName } from './Icon'

/** What the app looks like. Each model opens in the workspace that suits it. */
export type WorkspaceId = 'chat' | 'detect' | 'code'

export interface Workspace {
  id: WorkspaceId
  name: string
  icon: IconName
  /** False while it is being built: it can be looked at, but no model opens it by itself. */
  ready: boolean
}

export const WORKSPACES: Workspace[] = [
  { id: 'chat', name: 'Chat', icon: 'chat', ready: true },
  { id: 'detect', name: 'Detect', icon: 'detect', ready: false },
  { id: 'code', name: 'Code', icon: 'code', ready: false },
]

const READY = WORKSPACES.filter(w => w.ready).map(w => w.id)

/** The workspace a model opens in. */
export function workspaceFor(model?: Pick<Model, 'name' | 'capabilities'>, ready: WorkspaceId[] = READY): WorkspaceId {
  let suits: WorkspaceId = 'chat'
  if (model?.capabilities.includes('detect')) suits = 'detect'
  // Ollama does not say which models were made for coding, but their names do.
  else if (model && /code|codestral|devstral/i.test(model.name)) suits = 'code'
  return ready.includes(suits) ? suits : 'chat'
}
