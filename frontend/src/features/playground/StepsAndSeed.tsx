import type { DrawOptions } from '../../api'
import { Icon } from '../../Icon'
import { newSeed } from './draw'

const SHAPES: Record<DrawOptions['shape'], string> = { square: 'Square', landscape: 'Landscape', portrait: 'Portrait' }

export function Shape({ shape, onChange }: { shape: DrawOptions['shape']; onChange: (shape: DrawOptions['shape']) => void }) {
  return (
    <fieldset className="field">
      <legend>Shape</legend>
      <div className="choices pg-depths">
        {(Object.keys(SHAPES) as DrawOptions['shape'][]).map(s => (
          <label key={s} className="choice">
            <input type="radio" name="shape" checked={shape === s} onChange={() => onChange(s)} />
            {SHAPES[s]}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

/** A few numbers to choose one from, such as how many pictures. */
export function Numbers({ label, numbers, chosen, unit = '', onChange }: {
  label: string; numbers: number[]; chosen: number; unit?: string; onChange: (n: number) => void
}) {
  return (
    <fieldset className="field">
      <legend>{label}</legend>
      <div className="choices dr-counts" style={{ gridTemplateColumns: `repeat(${numbers.length}, 1fr)` }}>
        {numbers.map(n => (
          <label key={n} className="choice">
            <input type="radio" name={label} checked={chosen === n} onChange={() => onChange(n)} />{n}{unit}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

type Both = Pick<DrawOptions, 'steps' | 'seed'>

export function StepsAndSeed({ options: { steps, seed }, usual, makes, onChange }: {
  options: Both; usual: string; makes: string; onChange: (part: Partial<Both>) => void
}) {
  const number = (text: string, least: number, most: number) => Math.min(most, Math.max(least, parseInt(text) || 0))
  return (
    <>
      <div className="field pg-number">
        <label htmlFor="pg-steps">Steps</label>
        <input id="pg-steps" type="number" min={1} max={100} placeholder={usual ? `Usual: ${usual}` : 'Usual'} value={steps ?? ''}
          onChange={e => onChange({ steps: e.target.value ? number(e.target.value, 1, 100) : undefined })} />
        <div className="hint">More steps take longer. Leave it empty for what is usual for the model.</div>
      </div>
      <div className="field pg-number">
        <label htmlFor="pg-seed">Seed</label>
        <div className="dr-seed">
          <input id="pg-seed" type="number" min={0} max={2 ** 31 - 1} value={seed} onChange={e => onChange({ seed: number(e.target.value, 0, 2 ** 31 - 1) })} />
          <button className="btn btn-ghost" title="Random Seed" aria-label="Random Seed" onClick={() => onChange({ seed: newSeed() })}><Icon name="dice" /></button>
        </div>
        <div className="hint">The same seed and settings give the same {makes} again. If you run them again, Asthra takes a new seed.</div>
      </div>
    </>
  )
}
