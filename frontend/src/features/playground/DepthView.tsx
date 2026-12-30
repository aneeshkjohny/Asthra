import { useEffect, useMemo, useRef, useState, type CSSProperties } from 'react'
import { depthIn, paint, SCALE } from './depth'

function Colours({ map, swapped }: { map: string; swapped: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    let gone = false
    const grey = new Image()
    grey.src = `data:image/png;base64,${map}`
    void grey.decode().then(() => {
      const canvas = ref.current
      if (gone || !canvas) return
      canvas.width = grey.width
      canvas.height = grey.height
      const pen = canvas.getContext('2d')!
      pen.drawImage(grey, 0, 0)
      const points = pen.getImageData(0, 0, grey.width, grey.height)
      paint(points.data, swapped)
      pen.putImageData(points, 0, 0)
    })
    return () => { gone = true }
  }, [map, swapped])

  return <canvas ref={ref} aria-hidden="true" />
}

interface Props {
  pictures: string[]
  content: string // the result
  line: number // how much of the picture is seen before its depth begins, in percent
  onLine: (line: number) => void
}

/** Pictures with their depth over the right part, and a line between them that can be moved. */
export function DepthView({ pictures, content, line, onLine }: Props) {
  const [swapped, setSwapped] = useState(false)
  const seen = useMemo(() => depthIn(content), [content])

  return (
    <div className="ob">
      <div className="ob-pictures">
        {pictures.map((id, i) => {
          const name = pictures.length > 1 ? `Picture ${i + 1}` : 'The picture'
          return (
            <div className="ob-picture dp" key={id} style={{ '--line': `${line}%` } as CSSProperties}>
              <img src={`/api/uploads/${id}`} alt={name} />
              {seen[i] && (
                <>
                  <Colours map={seen[i].map} swapped={swapped} />
                  <input type="range" min={0} max={100} value={line} onChange={e => onLine(parseInt(e.target.value))}
                    aria-label={`Where the Depth Begins${pictures.length > 1 ? ` in Picture ${i + 1}` : ''}`} />
                  <i className="dp-line" />
                </>
              )}
            </div>
          )
        })}
      </div>
      {seen.length > 0 && (
        <div className="ob-side">
          <div className="dp-scale">
            <div style={{ background: `linear-gradient(to right, ${SCALE.join(', ')})` }} />
            <span>Far</span><span>Near</span>
          </div>
          <p className="hint">Move the line on the picture to compare. The numbers of the model have no unit: they only say what is nearer in the same picture.</p>
          <button className="btn btn-ghost" aria-pressed={swapped} onClick={() => setSwapped(s => !s)}>Swap Near and Far</button>
          <p className="hint">For a model that gives high numbers for what is far.</p>
        </div>
      )}
    </div>
  )
}
