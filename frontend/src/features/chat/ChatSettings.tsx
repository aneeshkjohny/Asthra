import { useEffect, useState } from 'react'
import type { Settings } from '../../api'
import { Icon } from '../../Icon'
import { useDialog } from '../../useDialog'

const TITLE = 'Settings for This Chat'
const USUAL = 0.7 // what the server uses if a chat says nothing

/** What counts for one chat. Whatever is not set stays unset, so that it follows the defaults. */
export function ChatSettings(p: { initial: Settings; project?: string; onSave: (s: Settings) => void; onClose: () => void }) {
  const [system, setSystem] = useState(p.initial.system ?? '')
  const [temperature, setTemperature] = useState(p.initial.temperature)
  const [limit, setLimit] = useState(p.initial.max_tokens ? String(p.initial.max_tokens) : '')
  const changed = system !== '' || temperature !== undefined || limit !== ''
  const dialogRef = useDialog<HTMLFormElement>()

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') p.onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [p.onClose])

  function save() {
    p.onSave({ ...p.initial, system: system.trim() || undefined, temperature, max_tokens: Number(limit) || undefined })
    p.onClose()
  }

  function clear() {
    setSystem('')
    setTemperature(undefined)
    setLimit('')
  }

  return (
    <div className="overlay" onClick={e => e.target === e.currentTarget && p.onClose()}>
      <form className="modal" ref={dialogRef} tabIndex={-1} role="dialog" aria-modal="true" aria-label={TITLE}
        onSubmit={e => { e.preventDefault(); save() }}>
        <div className="modal-head">
          <h2>{TITLE}</h2>
          <button type="button" className="icon-btn" onClick={p.onClose} aria-label="Close"><Icon name="close" /></button>
        </div>
        <div className="modal-body">
          <div className="field">
            <label htmlFor="chat-system">Instructions</label>
            <textarea id="chat-system" value={system} onChange={e => setSystem(e.target.value)}
              placeholder="For example: Answer briefly and in simple words." />
            <div className="hint">
              What the model keeps in mind in this chat (its system prompt).
              {p.project && <> The instructions of the project <b>{p.project}</b> count as well.</>}
            </div>
          </div>

          <div className="field">
            <label htmlFor="chat-temperature">Creativity</label>
            <div className="slider-row">
              <input id="chat-temperature" type="range" min={0} max={2} step={0.1} value={temperature ?? USUAL}
                onChange={e => setTemperature(parseFloat(e.target.value))} />
              <span className="slider-val">{(temperature ?? USUAL).toFixed(1)}</span>
            </div>
            <div className="hint">Low for facts and code, high for ideas and stories (the temperature). {USUAL} suits most chats.</div>
          </div>

          <div className="field">
            <label htmlFor="chat-limit">Reply Length Limit</label>
            <input id="chat-limit" type="text" inputMode="numeric" autoComplete="off" placeholder="No limit" value={limit}
              onChange={e => setLimit(e.target.value.replace(/\D/g, '').slice(0, 6))} />
            <div className="hint">In tokens: 1,000 are about 750 words. A longer reply is cut off there.</div>
          </div>

          <div className="modal-actions">
            {changed && <button type="button" className="btn btn-ghost first" onClick={clear}>Use Defaults</button>}
            <button type="button" className="btn btn-ghost" onClick={p.onClose}>Cancel</button>
            <button type="submit" className="btn btn-primary">Save</button>
          </div>
        </div>
      </form>
    </div>
  )
}
