import { Fragment, memo, useMemo, useRef } from 'react'
import type { ReviewOptions } from '../../api'
import { CopyButton } from '../../CopyButton'
import { Icon, type IconName } from '../../Icon'
import { Markdown } from '../chat/Markdown'
import { chosen, commentsIn, linesOf, type Comment, type Kind } from './review'
import type { Result } from './useRun'

const NONE: Comment[] = []
export const NAMES: Record<Kind, { name: string; icon: IconName }> = {
  bug: { name: 'Bug', icon: 'alert' },
  security: { name: 'Security', icon: 'alert' },
  speed: { name: 'Speed', icon: 'bulb' },
  clarity: { name: 'Readability', icon: 'bulb' },
  tip: { name: 'Suggestion', icon: 'bulb' },
}
const place = ({ line, lost }: Comment) => (line ? `Line ${line}` : lost ? 'Line Not Found' : 'Whole Code')

/** A comment, and the line it is about, which a suggested fix would replace. */
function Note({ of, line }: { of: Comment; line?: string }) {
  const { kind, comment, fix, said, lost } = of
  return (
    <div className="rv-note" data-kind={kind} role="note" aria-label={`${NAMES[kind].name}, ${place(of)}`} tabIndex={-1}>
      <strong><Icon name={NAMES[kind].icon} size={16} />{NAMES[kind].name}</strong>
      {said && <p className="hint">The model said line {said}. This is the line that it quotes.</p>}
      {lost && <p className="hint">It is about <code>{lost}</code></p>}
      <Markdown text={comment} />
      {fix && (
        <div className="code-block">
          <div className="code-head"><span className="code-lang">Suggested Fix</span><CopyButton text={fix} /></div>
          <pre>
            {line !== undefined && <del>{line}</del>}
            {fix.split('\n').map((added, i) => <ins key={i}>{added}</ins>)}
          </pre>
        </div>
      )}
    </div>
  )
}

/** The code with its comments. It can be long, so it is not made anew for each word that arrives. */
const Commented = memo(function Commented({ code, comments }: { code: string; comments: Comment[] }) {
  const lines = useMemo(() => linesOf(code), [code])
  const box = useRef<HTMLDivElement>(null)
  const notes = (line: number) => comments.map((c, i) => c.line === line && <Note key={i} of={c} line={lines[line - 1]} />)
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
            <button key={i} data-kind={c.kind} title={NAMES[c.kind].name} onClick={() => show(i)}>
              <Icon name={NAMES[c.kind].icon} size={14} />{place(c)}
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
export function ReviewView({ result, code, kinds }: { result: Result; code: string; kinds?: ReviewOptions['kinds'] }) {
  const all = commentsIn(result.content, code)
  const found = JSON.stringify(all && chosen(all, kinds))
  const comments = useMemo<Comment[] | null>(() => JSON.parse(found), [found])
  const done = result.state === 'done'
  const lost = comments?.filter(c => c.lost).length ?? 0
  const others = (all?.length ?? 0) - (comments?.length ?? 0)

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
      {done && comments?.length === 0 && !others && <p className="pg-note">No comments: the model found nothing to change.</p>}
      {done && others > 0 && <p className="pg-note">{others === 1 ? 'One comment is' : `${others} comments are`} not shown, because you did not ask for {others === 1 ? 'its kind' : 'their kinds'}.</p>}
      {done && lost > 0 && <p className="pg-note">{lost === 1 ? 'One comment is' : `${lost} comments are`} about code that is not there. {lost === 1 ? 'It is' : 'They are'} shown above your code.</p>}
      <Commented code={code} comments={comments ?? NONE} />
    </>
  )
}
