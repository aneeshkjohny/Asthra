import { useEffect, useState } from 'react'
import { api, type ModelServer } from '../../api'
import { destination, type Destination } from './modelServer'

const message = (e: unknown) => (e instanceof Error ? e.message : String(e))

/** The address of the Ollama that Asthra uses, for the whole app. */
export function ModelServerSettings({ onChanged }: { onChanged?: () => void }) {
  const [server, setServer] = useState<ModelServer | null>(null)
  const [address, setAddress] = useState('')
  const [asking, setAsking] = useState<Destination | null>(null) // before saving another computer's address
  const [loading, setLoading] = useState(true) // no typing yet: the address would land in the middle of it
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState<{ text: string; bad?: boolean } | null>(null)

  function show(current: ModelServer) {
    setServer(current)
    setAddress(current.url)
  }

  useEffect(() => {
    api.modelServer().then(show).catch(e => setNote({ text: message(e), bad: true })).finally(() => setLoading(false))
  }, [])

  async function run(action: () => Promise<{ text: string; bad?: boolean }>) {
    setBusy(true)
    setAsking(null)
    setNote(null)
    try {
      setNote(await action())
    } catch (e) {
      setNote({ text: message(e), bad: true })
    } finally {
      setBusy(false)
    }
  }

  const test = () => run(async () => {
    const result = await api.testModelServer(address)
    if (!result.ok) return { text: result.error, bad: true }
    const count = result.models === 1 ? '1 model' : `${result.models} models`
    return { text: `Connected: Ollama ${result.version ?? '(version unknown)'}, ${count}.` }
  })

  const save = () => run(async () => {
    show(await api.setModelServer(address))
    onChanged?.()
    return { text: 'Saved. Asthra uses this server from the next message on.' }
  })

  const backToDefault = () => run(async () => {
    show(await api.forgetModelServer())
    onChanged?.()
    return { text: 'Asthra uses the default server again.' }
  })

  function submit() {
    const to = destination(address)
    if (to && !to.here) setAsking(to)
    else void save()
  }

  return (
    <form className="field" onSubmit={e => { e.preventDefault(); if (!busy) submit() }}>
      <label htmlFor="set-server">Address of Ollama</label>
      <input
        id="set-server"
        type="text"
        inputMode="url"
        autoComplete="off"
        spellCheck={false}
        disabled={loading}
        value={address}
        onChange={e => { setAddress(e.target.value); setAsking(null); setNote(null) }}
      />
      <div className="hint">
        For every chat. Use this if your models run on another computer.
        {server && <> The default is <code>{server.default_url}</code>.</>}
      </div>

      {asking ? (
        <div className="confirm-box" role="alert">
          <p>Your chats and attached documents will be sent to <b>{asking.host}</b>.</p>
          {!asking.encrypted && (
            <p>This is not encrypted unless your network is (for example Tailscale or an SSH tunnel).</p>
          )}
          <div className="modal-actions">
            <button type="button" className="btn btn-ghost" autoFocus onClick={() => setAsking(null)}>Cancel</button>
            <button type="button" className="btn btn-primary" onClick={save}>Use {asking.host}</button>
          </div>
        </div>
      ) : (
        <div className="modal-actions">
          {server?.saved && (
            <button type="button" className="btn btn-ghost" disabled={busy} onClick={backToDefault}>Use default</button>
          )}
          <button type="button" className="btn btn-ghost" disabled={loading || busy} onClick={test}>Test connection</button>
          <button type="submit" className="btn btn-primary" disabled={loading || busy || address === server?.url}>Save</button>
        </div>
      )}
      <div className={`form-note ${note?.bad ? 'bad' : ''}`} role="status">{busy ? 'Connecting…' : note?.text}</div>
    </form>
  )
}
