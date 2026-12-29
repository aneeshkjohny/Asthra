import { useState } from 'react'
import { Icon } from '../../Icon'
import { withPreviewPolicy, type Artifact } from './artifact'

interface Props {
  artifact: Artifact
  onClose: () => void
}

function slugify(s: string): string {
  return (s || 'artifact').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40) || 'artifact'
}

export function ArtifactPane({ artifact, onClose }: Props) {
  const [copied, setCopied] = useState(false)
  const renderable = artifact.html !== ''

  function copy() {
    navigator.clipboard.writeText(artifact.code)
    setCopied(true)
    setTimeout(() => setCopied(false), 1400)
  }

  function download() {
    const body = artifact.html || artifact.code
    const blob = new Blob([body], { type: 'text/html' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = slugify(artifact.title) + '.html'
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(url), 5000)
  }

  return (
    <div className="artifact-pane">
      <div className="artifact-head">
        <div className="artifact-title-wrap">
          <span className="artifact-ico"><Icon name="artifact" /></span>
          <span className="artifact-title" title={artifact.title}>{artifact.title}</span>
          <span className="artifact-type">{artifact.type}</span>
        </div>
        <div className="artifact-actions">
          <button className="abtn" onClick={copy} title="Copy code">
            <Icon name={copied ? 'check' : 'copy'} /><span className="tip">{copied ? 'Copied' : 'Copy'}</span>
          </button>
          <button className="abtn" onClick={download} title="Download">
            <Icon name="download" /><span className="tip">Download</span>
          </button>
          <button className="abtn close" onClick={onClose} title="Close">
            <Icon name="close" /><span className="tip">Close</span>
          </button>
        </div>
      </div>

      <div className="artifact-body">
        {renderable ? (
          <iframe
            className="artifact-frame"
            title={artifact.title}
            sandbox="allow-scripts allow-forms"
            srcDoc={withPreviewPolicy(artifact.html)}
          />
        ) : (
          <div className="artifact-nopreview">
            <p>
              This is a <b>{artifact.type}</b> component. It can't be rendered here, but you can
              copy or download the code to run it.
            </p>
          </div>
        )}
      </div>
    </div>
  )
}
