import { useId, useRef, useState } from 'react'
import { api } from '../../api'
import { Icon } from '../../Icon'

const MOST = 20 // the server takes no more at once

interface Props {
  pictures: string[] // the IDs of those that were chosen
  several?: boolean
  onPick: (pictures: string[]) => void
  onError: (message: string) => void
}

export function PictureField({ pictures, several = false, onPick, onError }: Props) {
  const [sending, setSending] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  const id = useId() // several tests have such a field
  const [first] = pictures

  async function take(list: FileList | null) {
    const files = [...(list ?? [])].slice(0, several ? undefined : 1)
    if (!files.length || sending) return
    if (!files.every(f => /\.(png|jpe?g|webp)$/i.test(f.name))) return onError(several ? 'Choose PNG, JPEG or WebP pictures.' : 'Choose a PNG, JPEG or WebP picture.')
    if (several && pictures.length + files.length > MOST) return onError(`Choose at most ${MOST} pictures.`)
    setSending(true)
    const sent = several ? [...pictures] : []
    try {
      for (const file of files) sent.push((await api.upload(file)).id!)
    } catch (e) {
      onError(e instanceof Error ? e.message : String(e))
    } finally {
      setSending(false)
      if (sent.length) onPick(sent)
    }
  }

  return (
    <div className="field">
      <label htmlFor={id}>{several ? 'Pictures' : 'Picture'}</label>
      <input ref={input} id={id} type="file" hidden multiple={several} accept=".png,.jpg,.jpeg,.webp"
        onChange={async e => { const field = e.target; await take(field.files); field.value = '' }} />
      {several && pictures.length > 0 && (
        <div className="pg-thumbs">
          {pictures.map((picture, i) => (
            <button key={picture} title="Remove" aria-label={`Remove Picture ${i + 1}`} disabled={sending} onClick={() => onPick(pictures.filter(p => p !== picture))}>
              <img src={`/api/uploads/${picture}`} alt="" /><Icon name="close" size={14} />
            </button>
          ))}
        </div>
      )}
      <button className="pg-pick" disabled={sending} onClick={() => input.current?.click()}
        onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); void take(e.dataTransfer.files) }}>
        {first && !several ? <img src={`/api/uploads/${first}`} alt="" /> : <Icon name="image" size={24} />}
        {sending ? 'Uploading…' : several ? (first ? 'Add Pictures…' : 'Choose Pictures…') : first ? 'Change Picture…' : 'Choose Picture…'}
      </button>
      <div className="hint">{several ? 'Or drop them on this button. They can be PNG, JPEG or WebP pictures.' : 'Or drop one on this button. It can be a PNG, JPEG or WebP picture.'}</div>
    </div>
  )
}
