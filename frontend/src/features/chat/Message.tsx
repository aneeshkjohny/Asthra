import { memo, useState } from 'react'
import { Markdown } from './Markdown'
import type { Attachment, Message as Msg, ToolCall } from '../../api'
import { Icon } from '../../Icon'
import { KIND_ICON, attachmentsOf, describeSources, fmtBytes } from '../../util'

function formatArgs(args?: Record<string, unknown>): string {
  if (!args) return ''
  try {
    const s = JSON.stringify(args)
    return s.length > 140 ? s.slice(0, 140) + '…' : s
  } catch {
    return String(args)
  }
}

function ToolsBlock({ tools }: { tools: ToolCall[] }) {
  const [open, setOpen] = useState(false)
  return (
    <div className={`thinking tools ${open ? 'open' : ''}`}>
      <button className="thinking-head" aria-expanded={open} onClick={() => setOpen(o => !o)}>
        <Icon name="tool" size={16} />
        <span>Used {tools.length} {tools.length > 1 ? 'Tools' : 'Tool'}</span>
        <span className="caret"><Icon name="right" size={16} /></span>
      </button>
      {open && (
        <div className="thinking-body tools-body">
          {tools.map((t, i) => (
            <div className="tool-call" key={i}>
              <div className="tool-head">
                <code className="tool-name">{t.name}</code>
                {formatArgs(t.args) && <code className="tool-args">{formatArgs(t.args)}</code>}
              </div>
              {t.result != null && t.result !== '' && <pre className="tool-result">{t.result}</pre>}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function ThinkingBlock({ text }: { text: string }) {
  const [open, setOpen] = useState(false)
  return (
    <div className={`thinking ${open ? 'open' : ''}`}>
      <button className="thinking-head" aria-expanded={open} onClick={() => setOpen(o => !o)}>
        <Icon name="bulb" size={16} />
        <span>Thought Process</span>
        <span className="caret"><Icon name="right" size={16} /></span>
      </button>
      {open && <div className="thinking-body">{text}</div>}
    </div>
  )
}

function CopyText({ text }: { text: string }) {
  const [ok, setOk] = useState(false)
  return (
    <button
      className="action"
      onClick={() => {
        navigator.clipboard.writeText(text)
        setOk(true)
        setTimeout(() => setOk(false), 1400)
      }}
    >
      <Icon name={ok ? 'check' : 'copy'} size={15} />
      {ok ? 'Copied' : 'Copy'}
    </button>
  )
}

function imageSrc(a: Attachment): string {
  if (a.data_url) return a.data_url
  if (a.url) return a.url.startsWith('data:') ? a.url : a.url
  return `/api/uploads/${a.name}`
}

function UserAttachments({ msg }: { msg: Msg }) {
  const atts = attachmentsOf(msg)
  if (atts.length === 0) return null

  const images = atts.filter(a => a.kind === 'image')
  const docs = atts.filter(a => a.kind !== 'image')

  return (
    <>
      {images.length > 0 && (
        <div className="user-images">
          {images.map((a, i) => (
            <img key={i} src={imageSrc(a)} alt={a.name} />
          ))}
        </div>
      )}
      {docs.length > 0 && (
        <div className="user-docs">
          {docs.map((a, i) => (
            <span className="doc-chip" key={i} title={a.name}>
              <Icon name={KIND_ICON[a.kind] ?? 'file'} size={16} />
              <span className="doc-name">{a.name}</span>
              {a.size ? <span className="doc-size">{fmtBytes(a.size)}</span> : null}
            </span>
          ))}
        </div>
      )}
    </>
  )
}

interface Props {
  msg: Msg
  streaming?: boolean
  stats?: { duration_s: number; eval_count: number } | null
  isLast?: boolean
  onRegenerate?: () => void
  hasArtifact?: boolean
  onOpenArtifact?: () => void
  onEdit?: () => void
}

export const Message = memo(function Message({ msg, streaming, stats, isLast, onRegenerate, hasArtifact, onOpenArtifact, onEdit }: Props) {
  const isUser = msg.role === 'user'

  return (
    <div className={`msg ${isUser ? 'user' : 'assistant'}`}>
      {/* Beside the question, so that appearing after a reply does not push the reply down. */}
      {onEdit && <button className="action edit-action" onClick={onEdit}><Icon name="edit" size={15} />Edit</button>}
      <div className="body">
        <div className="sr-only">{isUser ? 'You' : 'Asthra'}</div>

        {isUser ? (
          <>
            <UserAttachments msg={msg} />
            {msg.content && <div className="user-content">{msg.content}</div>}
          </>
        ) : (
          <>
            {msg.thinking ? <ThinkingBlock text={msg.thinking} /> : null}
            {msg.tools && msg.tools.length > 0 ? <ToolsBlock tools={msg.tools} /> : null}
            <Markdown text={msg.content || (streaming ? '' : '')} streaming={streaming} />
            {msg.sources && msg.sources.length > 0 && (
              <div className="msg-sources">Only parts of long files were read: {describeSources(msg.sources)}</div>
            )}
            {!streaming && (msg.content || isLast) && (
              <div className="msg-actions">
                {hasArtifact && onOpenArtifact && (
                  <button className="action artifact-action" onClick={onOpenArtifact}>
                    <Icon name="artifact" size={15} />Open Artifact
                  </button>
                )}
                {msg.content && <CopyText text={msg.content} />}
                {isLast && onRegenerate && (
                  <button className="action" onClick={onRegenerate}>
                    <Icon name="refresh" size={15} />Regenerate
                  </button>
                )}
                {stats && (
                  <span className="msg-stats">
                    {((stats.eval_count || 0) / (stats.duration_s || 1)).toFixed(1)} tok/s · {stats.duration_s}s
                  </span>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
})
