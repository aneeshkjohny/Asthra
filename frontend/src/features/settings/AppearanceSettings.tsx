import { ACCENTS, shades } from '../../accent'
import { Icon } from '../../Icon'
import type { Look } from '../../useTheme'

/** How the app looks. Applies at once, so there is nothing to save. */
export function AppearanceSettings({ look }: { look: Look }) {
  const own = !ACCENTS.some(a => a.colour === look.accent)
  return (
    <>
      <fieldset className="field">
        <legend>Theme</legend>
        <div className="choices">
          {(['light', 'dark'] as const).map(theme => (
            <label key={theme} className="choice">
              <input type="radio" name="theme" checked={look.theme === theme} onChange={() => look.setTheme(theme)} />
              <Icon name={theme === 'light' ? 'sun' : 'moon'} />
              {theme === 'light' ? 'Light' : 'Dark'}
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="field">
        <legend>Colour</legend>
        <div className="choices">
          {ACCENTS.map(a => (
            <label key={a.name} className="choice">
              <input type="radio" name="accent" checked={look.accent === a.colour} onChange={() => look.setAccent(a.colour)} />
              <span className="swatch" style={{ background: shades(a.colour, look.theme).fill }} />
              {a.name}
            </label>
          ))}
        </div>
        <label className={`choice own ${own ? 'on' : ''}`}>
          <input type="color" aria-label="Your own colour" value={look.accent} onChange={e => look.setAccent(e.target.value)} />
          Your own colour
          {own && <Icon name="check" size={16} />}
        </label>
        <div className="hint">
          Asthra makes a colour lighter or darker where that is needed to read the text. Theme and colour are
          kept in this browser, for all chats.
        </div>
      </fieldset>
    </>
  )
}
