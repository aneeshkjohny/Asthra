import { useMemo, useState } from 'react'
import type { FoundObject } from '../../api'
import { isCertain, kindsIn, percent, seenIn } from './objects'

interface Props {
  pictures: string[]
  content: string // the result
  atLeast: number // percent
  colour: (name: string) => number
  hidden: string[] // kinds
  onHide: (kinds: string[]) => void
}

const place = ([left, top, width, height]: FoundObject['box']) =>
  ({ left: `${left * 100}%`, top: `${top * 100}%`, width: `${width * 100}%`, height: `${height * 100}%` })

/** Pictures with a frame around each object that a model found, and next to them what these are. */
export function ObjectsView({ pictures, content, atLeast, colour, hidden, onHide }: Props) {
  const [picked, setPicked] = useState<FoundObject | null>(null)
  const seen = useMemo(() => seenIn(content), [content])
  const kinds = kindsIn(seen, atLeast)
  const shown = pictures.map((_, i) => (seen[i]?.items ?? []).filter(item => isCertain(item, atLeast) && !hidden.includes(item.name)))
  const number = shown.flat().length
  const unsure = seen.flatMap(s => s.items).length
  const highlighted = shown.flat().includes(picked!) ? picked : null

  function pick(item: FoundObject, picture?: number) {
    setPicked(item === highlighted ? null : item)
    if (picture !== undefined && pictures.length > 1) document.getElementById(`ob-${pictures[picture]}`)?.scrollIntoView({ block: 'nearest' })
  }

  return (
    <div className="ob">
      <div className="ob-pictures">
        {pictures.map((id, i) => (
          <div className="ob-picture" id={`ob-${id}`} key={id}>
            <img src={`/api/uploads/${id}`} alt={pictures.length > 1 ? `Picture ${i + 1}` : 'The picture'} />
            {/* The large ones first, so that the small ones can be clicked. The list says the same in words. */}
            {[...shown[i]!].sort((a, b) => b.box[2] * b.box[3] - a.box[2] * a.box[3]).map(item => (
              <span key={seen[i]!.items.indexOf(item)} aria-hidden="true" data-colour={colour(item.name)} style={place(item.box)} onClick={() => pick(item)}
                className={['ob-frame', item === highlighted && 'on', highlighted && item !== highlighted && 'off',
                  item.box[1] < 0.06 && 'high', item.box[0] > 0.7 && 'right'].filter(Boolean).join(' ')}>
                <span><b>{item.name} </b>{percent(item.score)}</span>
              </span>
            ))}
          </div>
        ))}
      </div>
      {seen.length > 0 && (
        <div className="ob-side">
          <p className="pg-note" role="status">
            {number > 0 ? `${number} ${number === 1 ? 'object' : 'objects'}`
              : kinds.length > 0 ? 'All kinds are hidden.'
                : unsure > 0 ? `Nothing that is at least ${atLeast}% certain. With a lower Minimum Certainty there is more to see.`
                  : 'The model found nothing that it knows.'}
          </p>
          {kinds.length > 0 && (
            <div className="ob-kinds" role="group" aria-label="Kinds of Objects">
              {kinds.map(({ name, count }) => (
                <button key={name} aria-pressed={!hidden.includes(name)} title={hidden.includes(name) ? 'Show' : 'Hide'}
                  onClick={() => onHide(hidden.includes(name) ? hidden.filter(h => h !== name) : [...hidden, name])}>
                  <i data-colour={colour(name)} />{name}<span>{count}</span>
                </button>
              ))}
            </div>
          )}
          {shown.map((items, i) => items.length > 0 && (
            <div key={pictures[i]} role="group" aria-label={pictures.length > 1 ? `Objects in Picture ${i + 1}` : 'Objects'}>
              {pictures.length > 1 && <h3>Picture {i + 1}</h3>}
              {items.map(item => (
                <button key={seen[i]!.items.indexOf(item)} className="ob-item" aria-pressed={item === highlighted} onClick={() => pick(item, i)}>
                  <i data-colour={colour(item.name)} /><span>{item.name}</span>{percent(item.score)}
                </button>
              ))}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
