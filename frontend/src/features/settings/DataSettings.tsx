import { useEffect, useState } from 'react'
import { api, type DataInfo } from '../../api'

function AboutData({ info }: { info: DataInfo }) {
  return (
    <section className="field about-data" aria-label="About Your Data">
      <h3>About Your Data</h3>
      <dl>
        <dt>Chats</dt><dd><code>{info.database}</code></dd>
        <dt>Files</dt><dd><code>{info.uploads}</code></dd>
      </dl>
      <ul>
        <li>
          {info.models_on_this_computer
            ? 'Asthra sends your chats and files only to Ollama on this computer.'
            : `Your chats and files are sent to the model server at ${info.model_host}.`}
        </li>
        {info.cloud_models && <li>Cloud models are switched on. What you send to one goes to ollama.com.</li>}
        {info.python_tool && <li>The Python tool is switched on. Code written by a model can use your files and the network.</li>}
        {info.retention_days > 0 && <li>Chats not updated and test runs not used for {info.retention_days} days are removed when Asthra starts.</li>}
        <li>Asthra does not encrypt them. Anyone who can use your account on this computer can read them.</li>
      </ul>
    </section>
  )
}

/** Where the data is, taking everything out as one zip, and removing everything once the word is typed. */
export function DataSettings({ onError }: { onError?: (msg: string) => void }) {
  const [word, setWord] = useState('')
  const [busy, setBusy] = useState(false)
  const [info, setInfo] = useState<DataInfo | null>(null)

  useEffect(() => {
    api.dataInfo().then(setInfo).catch(e => onError?.(e instanceof Error ? e.message : String(e)))
  }, [])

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
      {info && <AboutData info={info} />}

      <div className="field">
        <a className="btn btn-ghost btn-link" href={api.exportAllUrl} download>Export Everything</a>
        <div className="hint">
          A zip of every chat, test run, project and attached file. It is not encrypted: keep it private.
        </div>
      </div>

      <form className="field" onSubmit={e => { e.preventDefault(); if (word === 'DELETE') deleteEverything() }}>
        <label htmlFor="set-delete">Delete Everything: Type DELETE to Confirm</label>
        <input id="set-delete" type="text" autoComplete="off" value={word} onChange={e => setWord(e.target.value)} />
        <div className="hint">
          Removes all chats, test runs, projects and uploaded files, with the copies kept from upgrades and restores.
          Your models, skills, the model server address, and backups saved elsewhere, stay. This cannot be undone.
        </div>
        <div className="modal-actions">
          <button type="submit" className="btn btn-danger" disabled={word !== 'DELETE' || busy}>
            Delete Everything
          </button>
        </div>
      </form>
    </>
  )
}
