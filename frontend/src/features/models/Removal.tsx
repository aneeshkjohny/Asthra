import { useState } from 'react'
import { Icon } from '../../Icon'

/** A button that removes something after asking once more. */
export function Removal({ name, onRemove }: { name: string; onRemove: () => void }) {
  const [asks, setAsks] = useState(false)
  if (!asks) return <button className="skills-row-del" title="Remove" aria-label={`Remove ${name}`} onClick={() => setAsks(true)}><Icon name="trash" size={16} /></button>
  return (
    <span className="skills-row-confirm">
      <button className="btn btn-danger" onClick={() => { setAsks(false); onRemove() }}>Remove</button>
      <button className="btn btn-ghost" autoFocus onClick={() => setAsks(false)}>Keep</button>
    </span>
  )
}
