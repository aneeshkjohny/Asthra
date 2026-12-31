import type { DrawOptions } from '../../api'
import { Icon } from '../../Icon'
import { newSeed } from './draw'

const SHAPES: Record<DrawOptions['shape'], string> = { square: 'Square', landscape: 'Landscape', portrait: 'Portrait' }

interface Props {
  options: DrawOptions
  usual: string // the number of steps of these models, if it is known
  onChange: (options: DrawOptions) => void
}

export function DrawSettings({ options, usual, onChange }: Props) {
  const { shape, count, steps, seed } = options
  const number = (text: string, least: number, most: number) => Math.min(most, Math.max(least, parseInt(text) || 0))
  return (
    <>
      <fieldset className="field">
        <legend>Shape</legend>
        <div className="choices pg-depths">
          {(Object.keys(SHAPES) as DrawOptions['shape'][]).map(s => (
            <label key={s} className="choice">
              <input type="radio" name="shape" checked={shape === s} onChange={() => onChange({ ...options, shape: s })} />
              {SHAPES[s]}
            </label>
          ))}
        </div>
      </fieldset>
      <fieldset className="field">
        <legend>Pictures</legend>
        <div className="choices dr-counts">
          {[1, 2, 3, 4].map(n => (
            <label key={n} className="choice">
              <input type="radio" name="count" checked={count === n} onChange={() => onChange({ ...options, count: n })} />{n}
            </label>
          ))}
        </div>
      </fieldset>
      <div className="field pg-number">
        <label htmlFor="pg-steps">Steps</label>
        <input id="pg-steps" type="number" min={1} max={100} placeholder={usual ? `Usual: ${usual}` : 'Usual'} value={steps ?? ''}
          onChange={e => onChange({ ...options, steps: e.target.value ? number(e.target.value, 1, 100) : undefined })} />
        <div className="hint">More steps take longer. Leave it empty for what is usual for the model.</div>
      </div>
      <div className="field pg-number">
        <label htmlFor="pg-seed">Seed</label>
        <div className="dr-seed">
          <input id="pg-seed" type="number" min={0} max={2 ** 31 - 1} value={seed} onChange={e => onChange({ ...options, seed: number(e.target.value, 0, 2 ** 31 - 1) })} />
          <button className="btn btn-ghost" title="Random Seed" aria-label="Random Seed" onClick={() => onChange({ ...options, seed: newSeed() })}><Icon name="dice" /></button>
        </div>
        <div className="hint">The same seed and settings give the same picture again. If you run them again, Asthra takes a new seed.</div>
      </div>
    </>
  )
}
