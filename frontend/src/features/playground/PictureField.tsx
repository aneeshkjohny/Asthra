import { useRef, useState } from 'react'
import { api } from '../../api'
import { Icon } from '../../Icon'

interface Props {
  picture?: string // the ID of the one that was chosen
  onPick: (picture: string) => void
  onError: (message: string) => void
}

export function PictureField({ picture, onPick, onError }: Props) {
  const [sending, setSending] = useState(false)
  const input = useRef<HTMLInputElement>(null)

  async function take(file?: File) {
    if (!file || sending) return
    if (!/\.(png|jpe?g|webp)$/i.test(file.name)) return onError('Choose a PNG, JPEG or WebP picture.')
    setSending(true)
    try {
      onPick((await api.upload(file)).id!)
    } catch (e) {
      onError(e instanceof Error ? e.message : String(e))
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="field">
      <label htmlFor="pg-picture">Picture</label>
      <input ref={input} id="pg-picture" type="file" hidden accept=".png,.jpg,.jpeg,.webp"
        onChange={e => { void take(e.target.files?.[0]); e.target.value = '' }} />
      <button className="pg-pick" disabled={sending} onClick={() => input.current?.click()}
        onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); void take(e.dataTransfer.files[0]) }}>
        {picture ? <img src={`/api/uploads/${picture}`} alt="" /> : <Icon name="image" size={24} />}
        {sending ? 'Uploading…' : picture ? 'Change Picture…' : 'Choose Picture…'}
      </button>
      <div className="hint">Or drop one on this button. It can be a PNG, JPEG or WebP picture.</div>
    </div>
  )
}
