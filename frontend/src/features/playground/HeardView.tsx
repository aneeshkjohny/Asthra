import { memo, useMemo } from 'react'
import { CopyButton } from '../../CopyButton'
import { heardIn, piecesOf, sentenceAt, type Sentence } from './heard'
import { clock } from './wav'

interface Props {
  content: string // the result
  running: boolean
  at: number // where the sound is, in seconds
  times: boolean
  unlike?: Set<number> // the words that another model heard differently, by their number
  onPlay: (from: number) => void
}

const Text = memo(function Text({ text, first, unlike }: { text: string; first: number; unlike?: Set<number> }) {
  let word = first
  return <>{piecesOf(text).map((p, i) => (p.word && unlike?.has(word++) ? <mark key={i}>{p.text}</mark> : p.text))}</>
})

/** What was said, sentence for sentence. Each can be played. */
export function HeardView({ content, running, at, times, unlike, onPlay }: Props) {
  const sentences = useMemo(() => heardIn(content), [content])
  const firsts = useMemo(() => { // the number of the first word of each
    let words = 0
    return sentences.map(s => { const first = words; words += piecesOf(s.text).filter(p => p.word).length; return first })
  }, [sentences])
  const now = at > 0 ? sentenceAt(sentences, at) : -1 // at 0, it was not played yet
  if (!sentences.length) return running ? null : <p className="pg-note">The model heard nobody speak.</p>

  const sentence = (s: Sentence, i: number) => (
    <span key={i} role="button" tabIndex={0} className="he-sentence" aria-current={i === now || undefined} title={`Play from ${clock(s.from)}`}
      onClick={() => onPlay(s.from)}
      onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onPlay(s.from) } }}>
      {times && <time>{clock(s.from)}</time>}
      <span dir="auto"><Text text={s.text} first={firsts[i]!} unlike={unlike} /></span>
    </span>
  )
  return (
    <div className="he">
      {!running && (
        <div className="he-head">
          {unlike && <p className="pg-note">{unlike.size === 0 ? 'Both models heard the same words.' : `${unlike.size} ${unlike.size === 1 ? 'word differs' : 'words differ'} from the other model.`}</p>}
          <CopyButton text={sentences.map(s => (times ? `${clock(s.from)} ${s.text}` : s.text)).join(times ? '\n' : ' ')} />
        </div>
      )}
      <div className={times ? 'he-lines' : 'he-text'}>
        {times ? sentences.map(sentence) : sentences.flatMap((s, i) => [sentence(s, i), ' '])}
      </div>
    </div>
  )
}
