import { useEffect, useId, useRef, useState } from 'react'
import { api } from '../../api'
import { Icon } from '../../Icon'
import { readSound } from './sound'
import { SoundPlayer } from './SoundPlayer'
import { useRecorder } from './useRecorder'
import { clock, LONGEST, toWav } from './wav'

interface Props {
  sound?: string // the ID of the one that was chosen
  hidden: boolean // then nothing may be recorded: nobody would see it
  onPick: (sound: string) => void
  onError: (message: string) => void
}

/** Opens a sound file, or records one. The browser converts it, so the server needs no program for that. */
export function SoundField({ sound, hidden, onPick, onError }: Props) {
  const [reading, setReading] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  const id = useId()
  const recorder = useRecorder(sound => take(sound, true), onError)
  const recording = recorder.seconds !== null

  useEffect(() => { if (hidden) recorder.stop() }, [hidden])

  async function take(file?: Blob, recorded = false) {
    if (!file || reading) return
    setReading(true)
    try {
      const wav = toWav(await readSound(file, recorded))
      onPick((await api.uploadSound(new Blob([wav], { type: 'audio/wav' }))).id)
    } catch (e) {
      onError(e instanceof Error ? e.message : String(e))
    } finally {
      setReading(false)
    }
  }

  return (
    <div className="field" onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); if (!recording) void take(e.dataTransfer.files[0]) }}>
      <label htmlFor={id}>Sound</label>
      <input ref={input} id={id} type="file" hidden accept="audio/*" onChange={async e => { const field = e.target; await take(field.files?.[0]); field.value = '' }} />
      {recording ? (
        <div className="so-recording">
          <span role="status"><i />Recording…</span><span className="so-time">{clock(recorder.seconds ?? 0)}</span>
          <button className="btn btn-primary" onClick={recorder.stop}><Icon name="stop" size={16} />Stop Recording</button>
        </div>
      ) : (
        <>
          {sound && !reading && <SoundPlayer key={sound} sound={sound} />}
          <div className="so-choose">
            <button className="btn btn-ghost" disabled={reading} onClick={() => input.current?.click()}><Icon name="file" size={16} />Open File…</button>
            <button className="btn btn-ghost" disabled={reading} onClick={() => void recorder.start()}><Icon name="mic" size={16} />Record</button>
          </div>
        </>
      )}
      <div className="hint" role={reading ? 'status' : undefined}>{reading ? 'Reading the sound…' : `${recording ? '' : 'Or drop a file here. '}At most ${LONGEST / 60} minutes. It stays on this computer.`}</div>
    </div>
  )
}
