import { useRef, type ReactNode } from 'react'
import { Icon } from '../../Icon'
import { linesOf, textOf } from './review'

export interface Code {
  text: string
  file?: string // its name, if it was opened from one
}

interface OpenProps {
  onOpen: (code: Code) => void
  onError: (message: string) => void
}

const open = (file: File | undefined, { onOpen, onError }: OpenProps) =>
  file && void textOf(file).then(text => onOpen({ text, file: file.name }), (e: Error) => onError(e.message))

/** What stands above the code, while it is written and while it is shown with its comments. */
export function CodeBar({ code, disabled, children, ...props }: OpenProps & { code: Code; disabled: boolean; children: ReactNode }) {
  const input = useRef<HTMLInputElement>(null)
  const lines = code.text.trim() ? linesOf(code.text).length : 0
  return (
    <div className="pg-bar">
      <strong>{code.file ?? 'Your Code'}</strong>
      {lines > 0 && <span>{lines === 1 ? '1 line' : `${lines} lines`}</span>}
      <input ref={input} type="file" hidden aria-label="File with Code" onChange={e => { open(e.target.files?.[0], props); e.target.value = '' }} />
      <div>
        <button className="btn btn-ghost" disabled={disabled} onClick={() => input.current?.click()}><Icon name="file" size={16} />Open a File…</button>
        {children}
      </div>
    </div>
  )
}

/** Where code is written or pasted, with the numbers that its comments will refer to. */
export function CodeInput({ label, code, focused, placeholder, start, onChange, onRun, ...props }: OpenProps & {
  label: string
  code: Code
  focused: boolean
  placeholder: string
  start: { about: string; examples: { name: string; text: string }[] }
  onChange: (code: Code) => void
  onRun: () => void
}) {
  const numbers = useRef<HTMLPreElement>(null)
  const empty = !code.text.trim()
  return (
    <div className="pg-write" onDragOver={e => { if (e.dataTransfer.types.includes('Files')) e.preventDefault() }}
      onDrop={e => { if (e.dataTransfer.files.length) { e.preventDefault(); open(e.dataTransfer.files[0], props) } }}>
      <div className="pg-editor">
        <pre ref={numbers} className="pg-lines-of" aria-hidden>{code.text.split('\n').map((_, i) => i + 1).join('\n')}</pre>
        <textarea aria-label={label} className="pg-source" autoFocus={focused} spellCheck={false} wrap="off" maxLength={200_000}
          value={code.text} placeholder={placeholder}
          onScroll={e => { if (numbers.current) numbers.current.style.transform = `translateY(${-e.currentTarget.scrollTop}px)` }}
          // An empty field, or one whose whole text is replaced, no longer has the code of that file.
          onChange={e => onChange({ text: e.target.value, file: e.target.value ? code.file : undefined })}
          onPaste={({ currentTarget: at }) => { if (code.file && at.selectionStart === 0 && at.selectionEnd === at.value.length) onChange({ text: code.text }) }}
          onKeyDown={e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); onRun() } }} />
      </div>
      {empty && (
        <div className="pg-examples">
          <p className="hint">{start.about} You can also drop a file here, or try one of these:</p>
          <div className="suggestions">
            {start.examples.map(({ name, text }) => (
              <button key={name} className="suggestion" onClick={() => onChange({ text })}>{name}</button>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
