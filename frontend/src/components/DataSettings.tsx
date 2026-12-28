import { useState } from 'react'
import { api } from '../api'

/** Take everything out as one zip, or remove everything once the word is typed. */
export function DataSettings({ onError }: { onError?: (msg: string) => void }) {
  const [word, setWord] = useState('')
  const [busy, setBusy] = useState(false)

  async function deleteEverything() {
    setBusy(true)
    try {
      await api.deleteEverything()
      window.location.reload() // start again from the empty state
    } catch (e) {
      onError?.(e instanceof Error ? e.message : String(e))
      setBusy(false)
    }
  }

  return (
    <>
      <div className="field">
        <a className="btn btn-ghost btn-link" href={api.exportAllUrl} download>Export everything</a>
        <div className="hint">
          A zip of every chat, project and attached file. It is not encrypted: keep it private.
        </div>
      </div>

      <form className="field" onSubmit={e => { e.preventDefault(); if (word === 'DELETE') deleteEverything() }}>
        <label htmlFor="set-delete">Delete everything: type DELETE to confirm</label>
        <input id="set-delete" type="text" autoComplete="off" value={word} onChange={e => setWord(e.target.value)} />
        <div className="hint">
          Removes all chats, projects and uploaded files, with the copies kept from upgrades and restores.
          Your skills, and backups saved elsewhere, stay. This cannot be undone.
        </div>
        <div className="modal-actions">
          <button type="submit" className="btn btn-danger" disabled={word !== 'DELETE' || busy}>
            Delete everything
          </button>
        </div>
      </form>
    </>
  )
}
