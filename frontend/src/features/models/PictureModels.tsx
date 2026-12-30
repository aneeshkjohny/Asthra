import type { PictureModel } from '../../api'
import { whatIsMissing } from './models'
import { Removal } from './Removal'

interface Props {
  models: PictureModel[]
  isComing: (name: string) => boolean
  onContinue: (name: string) => void
  onRemove: (name: string) => void
}

/** The models for pictures and video that were added, also those of which only a part is there. */
export function PictureModels({ models, isComing, onContinue, onRemove }: Props) {
  return models.map(m => (
    <div className="model-row" key={m.name}>
      <span className="model-row-text"><b>{m.name}</b>
        <span className="model-about">{whatIsMissing(m)} · Makes {m.makes} · {m.kind}</span>
      </span>
      {isComing(m.name) ? <span className="model-state">On Its Way</span> : (
        <>
          {!m.installed && <button className="btn btn-primary" aria-label={`Continue ${m.name}`} onClick={() => onContinue(m.name)}>Continue</button>}
          <Removal name={m.name} onRemove={() => onRemove(m.name)} />
        </>
      )}
    </div>
  ))
}
