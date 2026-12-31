import type { KeptModel } from '../../api'
import { whatIsMissing } from './models'
import { Removal } from './Removal'

interface Props<T> {
  models: T[]
  about: (model: T) => string // what it is for
  isComing: (name: string) => boolean
  onContinue: (name: string) => void
  onRemove: (name: string) => void
}

/** The models that Asthra downloaded itself, also those of which only a part is there. */
export function KeptModels<T extends KeptModel>({ models, about, isComing, onContinue, onRemove }: Props<T>) {
  return models.map(m => (
    <div className="model-row" key={m.name}>
      <span className="model-row-text"><b>{m.name}</b>
        <span className="model-about">{whatIsMissing(m)} · {about(m)}</span>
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
