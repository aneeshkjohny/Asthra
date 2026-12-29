import { isValidElement, useState, type ReactNode } from 'react'
import { Icon } from './Icon'

/** What is shown, as text. Highlighted code is not one string but many coloured pieces. */
function textOf(shown: ReactNode): string {
  if (Array.isArray(shown)) return shown.map(textOf).join('')
  if (isValidElement<{ children?: ReactNode }>(shown)) return textOf(shown.props.children)
  return typeof shown === 'string' || typeof shown === 'number' ? String(shown) : ''
}

export function CopyButton({ text }: { text: ReactNode }) {
  const [copied, setCopied] = useState(false)
  return (
    <button
      className={`copy-btn ${copied ? 'copied' : ''}`}
      onClick={() => {
        navigator.clipboard.writeText(textOf(text)).then(() => {
          setCopied(true)
          setTimeout(() => setCopied(false), 1600)
        })
      }}
    >
      <Icon name={copied ? 'check' : 'copy'} size={14} />
      {copied ? 'Copied' : 'Copy'}
    </button>
  )
}
