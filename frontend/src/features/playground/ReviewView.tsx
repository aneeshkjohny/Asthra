import { Fragment, memo, useMemo, useRef } from 'react'
import { CopyButton } from '../../CopyButton'
import { Icon, type IconName } from '../../Icon'
import { Markdown } from '../chat/Markdown'
import { commentsIn, linesOf, type Comment, type Kind } from './review'
import type { Result } from './useRun'

const NONE: Comment[] = []
const KINDS: Record<Kind, { name: string; icon: IconName }> = {
  bug: { name: 'Bug', icon: 'alert' },
  security: { name: 'Security', icon: 'alert' },
  tip: { name: 'Suggestion', icon: 'bulb' },
}
const place = (line: number) => (line ? `Line ${line}` : 'Whole Code')

function Note({ of: { line, kind, comment, fix } }: { of: Comment }) {
  return (
    <div className="rv-note" data-kind={kind} role="note" aria-label={`${KINDS[kind].name}, ${place(line)}`} tabIndex={-1}>
      <strong><Icon name={KINDS[kind].icon} size={16} />{KINDS[kind].name}</strong>
      <Markdown text={comment} />
      {fix && (
        <div className="code-block">
          <div className="code-head"><span className="code-lang">Suggested Fix</span><CopyButton text={fix} /></div>
          <pre>{fix}</pre>
        </div>
      )}
    </div>
  )
}

/** The code with its comments. It can be long, so it is not made anew for each word that arrives. */
const Commented = memo(function Commented({ code, comments }: { code: string; comments: Comment[] }) {
  const lines = useMemo(() => linesOf(code), [code])
  const box = useRef<HTMLDivElement>(null)
  const notes = (line: number) => comments.map((c, i) => c.line === line && <Note key={i} of={c} />)
  const marked = new Set(comments.map(c => c.line))

  function show(i: number) {
    const note = box.current?.querySelectorAll<HTMLElement>('.rv-note')[i] // they are in the same order
    note?.scrollIntoView({ block: 'center' })
    note?.focus({ preventScroll: true })
  }

  return (
    <div ref={box} className="rv">
      {comments.length > 0 && (
        <nav aria-label="Comments">
          {comments.map((c, i) => (
            <button key={i} data-kind={c.kind} title={KINDS[c.kind].name} onClick={() => show(i)}>
              <Icon name={KINDS[c.kind].icon} size={14} />{place(c.line)}
            </button>
          ))}
        </nav>
      )}
      {notes(0)}
      <div className="rv-code" role="region" aria-label="Code">
        {lines.map((line, i) => (
          <Fragment key={i}>
            <div className={`rv-line ${marked.has(i + 1) ? 'marked' : ''}`}><span>{i + 1}</span><code>{line}</code></div>
            {marked.has(i + 1) && notes(i + 1)}
          </Fragment>
        ))}
      </div>
    </div>
  )
})

/** The code that was reviewed, with each comment below its line. */
export function ReviewView({ result, code }: { result: Result; code: string }) {
  const found = JSON.stringify(commentsIn(result.content, code))
  const comments = useMemo<Comment[] | null>(() => JSON.parse(found), [found])
  const done = result.state === 'done'

  if (done && !comments) {
    return (
      <>
        <p className="pg-note">{result.content.trim() ? 'This answer is not a list of comments, so they cannot be shown at the lines.' : 'The model gave no answer.'}</p>
        <Markdown text={result.content} />
      </>
    )
  }
  return (
    <>
      {done && comments?.length === 0 && <p className="pg-note">No comments: the model found nothing to change.</p>}
      <Commented code={code} comments={comments ?? NONE} />
    </>
  )
}
