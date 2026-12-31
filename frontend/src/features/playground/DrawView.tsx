import { useState } from 'react'
import type { DrawOptions } from '../../api'
import { Icon } from '../../Icon'
import { drawnIn, fileName } from './draw'
import type { Result } from './useRun'

interface Props {
  result: Result
  description: string
  shape?: DrawOptions['shape']
}

/** The pictures that a model made: one large, and all of them as small ones below it. */
export function DrawView({ result, description, shape = 'square' }: Props) {
  const [at, setAt] = useState(0)
  const pictures = drawnIn(result.content)
  const shown = Math.min(at, pictures.length - 1)

  if (!pictures.length) {
    if (result.state === 'stopped') return <p className="pg-wait">Stopped, so there is no picture.</p>
    return (
      <div className={`dr-coming ${shape}`} aria-hidden="true">
        <span className="spinner" />{result.about}
      </div>
    )
  }
  return (
    <div className="dr">
      <img className="dr-large" src={`/api/uploads/${pictures[shown]}`} alt={description} />
      <div className="dr-below">
        {pictures.length > 1 && (
          <div className="dr-all" role="group" aria-label="Pictures">
            {pictures.map((id, i) => (
              <button key={id} aria-label={`Picture ${i + 1}`} aria-pressed={i === shown} onClick={() => setAt(i)}>
                <img src={`/api/uploads/${id}`} alt="" />
              </button>
            ))}
          </div>
        )}
        <a className="btn btn-ghost" href={`/api/uploads/${pictures[shown]}`} download={fileName(description, pictures.length > 1 ? shown + 1 : 0)}>
          <Icon name="download" size={16} />Save Picture
        </a>
      </div>
    </div>
  )
}
