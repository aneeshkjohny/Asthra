import type { IconName } from './Icon'

export type WorkspaceId = 'chat' | 'playground'

/** Talking to a model, and testing what one can do. */
export const WORKSPACES: { id: WorkspaceId; name: string; icon: IconName }[] = [
  { id: 'chat', name: 'Chat', icon: 'chat' },
  { id: 'playground', name: 'Playground', icon: 'bench' },
]
