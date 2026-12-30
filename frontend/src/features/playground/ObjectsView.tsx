import { useMemo, useRef, useState } from 'react'
import type { FoundObject } from '../../api'
import { amount, isCertain, kindsIn, seenIn } from './objects'

interface Props {
  pictures: string[]
  content: string // the result
  atLeast: number // percent
  strength: number // of the colours of shapes, from 0 to 1
  colour: (name: string) => number
  hidden: string[] // kinds
  onHide: (kinds: string[]) => void
}

const place = ([left, top, width, height]: FoundObject['box']) =>
  ({ left: `${left * 100}%`, top: `${top * 100}%`, width: `${width * 100}%`, height: `${height * 100}%` })

const picture = (shape: string) => `data:image/png;base64,${shape}`
const smallestLast = (items: FoundObject[]) => [...items].sort((a, b) => b.box[2] * b.box[3] - a.box[2] * a.box[3])

/** The smallest shape at this place, which is given in shares of the picture. */
async function shapeAt(items: FoundObject[], x: number, y: number): Promise<FoundObject | undefined> {
  const pen = new OffscreenCanvas(1, 1).getContext('2d')!
  for (const item of smallestLast(items).reverse()) {
    const [left, top, width, height] = item.box
    const across = (x - left) / width, down = (y - top) / height
    if (!item.shape || across < 0 || across >= 1 || down < 0 || down >= 1) continue
    const image = new Image()
    image.src = picture(item.shape)
    await image.decode()
    pen.clearRect(0, 0, 1, 1)
    pen.drawImage(image, -Math.floor(across * image.width), -Math.floor(down * image.height))
    if (pen.getImageData(0, 0, 1, 1).data[3]) return item
  }
}

/** Pictures with a frame around each object that a model found, or its shape, and next to them what these are. */
export function ObjectsView({ pictures, content, atLeast, strength, colour, hidden, onHide }: Props) {
  const [picked, setPicked] = useState<FoundObject | null>(null)
  const shownIn = useRef<HTMLDivElement>(null) // the pictures
  const seen = useMemo(() => seenIn(content), [content])
  const kinds = kindsIn(seen, atLeast)
  const shown = pictures.map((_, i) => (seen[i]?.items ?? []).filter(item => isCertain(item, atLeast) && !hidden.includes(item.name)))
  const inKinds = seen.some(s => s.items.some(item => item.share != null)) // each with all of its points
  const number = inKinds ? kinds.filter(k => !hidden.includes(k.name)).length : shown.flat().length
  const things = inKinds ? ['kind', 'kinds'] : ['object', 'objects']
  const unsure = seen.flatMap(s => s.items).length
  const highlighted = shown.flat().includes(picked!) ? picked : null

  function pick(item?: FoundObject, picture?: number) {
    setPicked(!item || item === highlighted ? null : item)
    if (picture !== undefined && pictures.length > 1) shownIn.current?.children[picture]?.scrollIntoView({ block: 'nearest' })
  }

  return (
    <div className="ob">
      <div className="ob-pictures" ref={shownIn}>
        {pictures.map((id, i) => (
          <div className="ob-picture" key={id} onClick={async e => {
            const { x, y, width, height } = e.currentTarget.getBoundingClientRect()
            if (shown[i]!.some(item => item.shape)) pick(await shapeAt(shown[i]!, (e.clientX - x) / width, (e.clientY - y) / height))
          }}>
            <img src={`/api/uploads/${id}`} alt={pictures.length > 1 ? `Picture ${i + 1}` : 'The picture'} />
            {/* The large ones first, so that the small ones can be clicked. The list says the same in words. */}
            {smallestLast(shown[i]!).map(item => (
              <span key={seen[i]!.items.indexOf(item)} aria-hidden="true" data-colour={colour(item.name)} style={place(item.box)}
                onClick={item.shape ? undefined : () => pick(item)}
                className={['ob-frame', item.shape && 'shaped', inKinds && 'spread', item === highlighted && 'on', highlighted && item !== highlighted && 'off',
                  item.box[1] < 0.06 && 'high', item.box[0] > 0.7 && 'right'].filter(Boolean).join(' ')}>
                {item.shape && <i style={{ maskImage: `url(${picture(item.shape)})`, opacity: strength }} />}
                {(!inKinds || item === highlighted) && <span><b>{item.name} </b>{amount(item)}</span>}
              </span>
            ))}
          </div>
        ))}
      </div>
      {seen.length > 0 && (
        <div className="ob-side">
          <p className="pg-note" role="status">
            {number > 0 ? `${number} ${things[number === 1 ? 0 : 1]}`
              : kinds.length > 0 ? 'All kinds are hidden.'
                : unsure > 0 ? `Nothing that is at least ${atLeast}% certain. With a lower Minimum Certainty there is more to see.`
                  : 'The model found nothing that it knows.'}
          </p>
          {kinds.length > 0 && (
            <div className="ob-kinds" role="group" aria-label="Kinds of Objects">
              {kinds.map(({ name, count }) => (
                <button key={name} aria-pressed={!hidden.includes(name)} title={hidden.includes(name) ? 'Show' : 'Hide'}
                  onClick={() => onHide(hidden.includes(name) ? hidden.filter(h => h !== name) : [...hidden, name])}>
                  <i data-colour={colour(name)} />{name}{!inKinds && <span>{count}</span>}
                </button>
              ))}
            </div>
          )}
          {shown.map((items, i) => items.length > 0 && (
            <div key={pictures[i]} role="group" aria-label={`${inKinds ? 'Shares' : 'Objects'}${pictures.length > 1 ? ` in Picture ${i + 1}` : ''}`}>
              {pictures.length > 1 && <h3>Picture {i + 1}</h3>}
              {items.map(item => (
                <button key={seen[i]!.items.indexOf(item)} className="ob-item" aria-pressed={item === highlighted} onClick={() => pick(item, i)}>
                  <i data-colour={colour(item.name)} /><span>{item.name}</span>{amount(item)}
                </button>
              ))}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
