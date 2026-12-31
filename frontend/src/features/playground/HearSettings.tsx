import type { HearOptions } from '../../api'
import { LANGUAGES } from './heard'

interface Props {
  options: HearOptions
  times: boolean
  onChange: (options: HearOptions) => void
  onTimes: (shown: boolean) => void
}

export function HearSettings({ options, times, onChange, onTimes }: Props) {
  return (
    <>
      <div className="field">
        <label htmlFor="pg-language">Language</label>
        <select id="pg-language" value={options.language ?? ''} onChange={e => onChange(e.target.value ? { language: e.target.value } : {})}>
          <option value="">Detect</option>
          {LANGUAGES.map(({ code, name }) => <option key={code} value={code}>{name}</option>)}
        </select>
        <div className="hint">The one that is spoken. To detect it, a model goes by the first half minute in which somebody speaks.</div>
      </div>
      <div className="field">
        <label className="choice"><input type="checkbox" checked={times} onChange={e => onTimes(e.target.checked)} />Show Times</label>
      </div>
    </>
  )
}
