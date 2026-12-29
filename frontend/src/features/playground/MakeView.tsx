import { useDeferredValue, useEffect, useMemo, useRef, useState } from 'react'
import { CopyButton } from '../../CopyButton'
import { highlight } from '../../highlight'
import { Markdown } from '../chat/Markdown'
import { PageFrame } from '../chat/PageFrame'
import { pageIn } from './tasks'
import type { Result } from './useRun'

/** The code of a page while it is written, and the page itself once it is complete. */
export function MakeView({ result }: { result: Result }) {
  const [tab, setTab] = useState<'preview' | 'code'>('preview')
  const page = useMemo(() => pageIn(result.content), [result.content])
  const code = useDeferredValue(page?.code ?? '') // colouring can lag behind a fast model
  const coloured = useMemo(() => ({ __html: highlight(code, 'xml') }), [code])
  const box = useRef<HTMLPreElement>(null)
  const atEnd = useRef(true) // false while the reader is scrolled up
  const writing = result.state === 'running' || result.state === 'waiting', done = result.state === 'done'

  useEffect(() => {
    if (writing && atEnd.current && box.current) box.current.scrollTop = box.current.scrollHeight
  }, [writing, coloured])

  if (!page && !writing) {
    return (
      <>
        {done && <p className="pg-note">{result.content.trim() ? 'There is no page in this reply.' : 'The model gave no answer.'}</p>}
        <Markdown text={result.content} />
      </>
    )
  }
  const showing = done ? tab : 'code'
  return (
    <div className="pg-make" data-tab={showing}>
      <div className="pg-tabs" role="group" aria-label="View">
        <button aria-pressed={showing === 'preview'} disabled={!done} onClick={() => setTab('preview')}>Preview</button>
        <button aria-pressed={showing === 'code'} onClick={() => setTab('code')}>Code</button>
      </div>
      <section className="pg-part pg-code" aria-label="Code">
        <div className="code-head"><span className="code-lang">html</span>{page && <CopyButton text={page.code} />}</div>
        <pre ref={box} tabIndex={0} onScroll={e => {
          const el = e.currentTarget
          atEnd.current = el.scrollHeight - el.scrollTop - el.clientHeight < 60
        }}><code className="hljs" dangerouslySetInnerHTML={coloured} /></pre>
      </section>
      <section className="pg-part pg-page" aria-label="Preview">
        <div className="code-head"><span className="pg-page-title">{done && page ? page.title : 'Preview'}</span></div>
        {done && page
          ? <PageFrame title={page.title} html={page.html} />
          : <p className="pg-wait">{writing ? 'The page opens when its code is complete.' : 'The code is not complete, so there is no page to show.'}</p>}
      </section>
    </div>
  )
}
