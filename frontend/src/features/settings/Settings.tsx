import { useEffect, useState } from 'react'
import type { Settings as S, Skill } from '../../api'
import type { Look } from '../../useTheme'
import { Icon } from '../../Icon'
import { AppearanceSettings } from './AppearanceSettings'
import { DataSettings } from './DataSettings'
import { ModelServerSettings } from './ModelServerSettings'
import { SkillsManager } from '../skills/SkillsManager'
import { useDialog } from '../../useDialog'

export type Tab = 'prefs' | 'look' | 'skills' | 'server' | 'data'

const TITLES: Record<Tab, string> = {
  prefs: 'Chat settings', look: 'Appearance', skills: 'Skills', server: 'Model server', data: 'Your data',
}

interface Props {
  initial: S
  modelCapabilities: string[]
  onSave: (s: S) => void
  onClose: () => void
  look: Look
  initialTab?: Tab
  skills?: Skill[]
  onSkillsChanged?: () => void
  onServerChanged?: () => void
  onError?: (msg: string) => void
}

export function SettingsModal(p: Props) {
  const [tab, setTab] = useState<Tab>(p.initialTab ?? 'prefs')
  const [system, setSystem] = useState(p.initial.system ?? '')
  const [temperature, setTemperature] = useState(p.initial.temperature ?? 0.7)
  const [maxTokens, setMaxTokens] = useState(p.initial.max_tokens ?? 2048)
  const [think, setThink] = useState(p.initial.think ?? false)
  const supportsThink = p.modelCapabilities.includes('thinking')
  const dialogRef = useDialog<HTMLDivElement>()

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') p.onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [p.onClose])

  function save() {
    p.onSave({
      system: system.trim() || undefined,
      temperature,
      max_tokens: maxTokens,
      think: supportsThink ? think : false,
    })
    p.onClose()
  }

  return (
    <div className="overlay" onClick={e => e.target === e.currentTarget && p.onClose()}>
      <div className={`modal ${tab === 'skills' ? 'wide' : ''}`} ref={dialogRef} tabIndex={-1}
        role="dialog" aria-modal="true" aria-label={TITLES[tab]}>
        <div className="modal-head">
          <h2>{TITLES[tab]}</h2>
          <button className="icon-btn" onClick={p.onClose} aria-label="Close"><Icon name="close" /></button>
        </div>
        <div className="modal-tabs">
          <button className={`tab ${tab === 'prefs' ? 'on' : ''}`} onClick={() => setTab('prefs')}>Preferences</button>
          <button className={`tab ${tab === 'look' ? 'on' : ''}`} onClick={() => setTab('look')}>Appearance</button>
          <button className={`tab ${tab === 'skills' ? 'on' : ''}`} onClick={() => setTab('skills')}>Skills</button>
          <button className={`tab ${tab === 'server' ? 'on' : ''}`} onClick={() => setTab('server')}>Model server</button>
          <button className={`tab ${tab === 'data' ? 'on' : ''}`} onClick={() => setTab('data')}>Data</button>
        </div>
        <div className="modal-body">
          {tab === 'prefs' ? (
          <>
          <div className="field">
            <label htmlFor="set-system">System prompt</label>
            <textarea
              id="set-system"
              value={system}
              onChange={e => setSystem(e.target.value)}
              placeholder="You are a helpful, precise assistant. (optional)"
            />
            <div className="hint">Instructions for this chat only. Projects have their own.</div>
          </div>

          <div className="field">
            <label>Temperature</label>
            <div className="slider-row">
              <input
                aria-label="Temperature"
                type="range" min={0} max={2} step={0.1}
                value={temperature}
                onChange={e => setTemperature(parseFloat(e.target.value))}
              />
              <span className="slider-val">{temperature.toFixed(1)}</span>
            </div>
            <div className="hint">Lower = more focused and deterministic · Higher = more creative.</div>
          </div>

          <div className="field">
            <label htmlFor="set-max">Reply length limit</label>
            <input
              id="set-max"
              type="text"
              value={maxTokens}
              onChange={e => setMaxTokens(parseInt(e.target.value.replace(/\D/g, '')) || 0)}
            />
            <div className="hint">In tokens (roughly ¾ of a word each). 0 = model default.</div>
          </div>

          {supportsThink && (
            <div className="field">
              <div className="toggle-row">
                <div>
                  <label style={{ marginBottom: 0 }}>Thinking</label>
                  <div className="hint" style={{ marginTop: 2 }}>Let the model reason step-by-step before answering.</div>
                </div>
                <button type="button" role="switch" aria-checked={think} aria-label="Thinking"
                  className={`switch ${think ? 'on' : ''}`} onClick={() => setThink(t => !t)}>
                  <span className="knob" />
                </button>
              </div>
            </div>
          )}

          <div className="modal-actions">
            <button className="btn btn-ghost" onClick={p.onClose}>Cancel</button>
            <button className="btn btn-primary" onClick={save}>Save</button>
          </div>
          </>
          ) : tab === 'look' ? (
            <AppearanceSettings look={p.look} />
          ) : tab === 'server' ? (
            <ModelServerSettings onChanged={p.onServerChanged} />
          ) : tab === 'data' ? (
            <DataSettings onError={p.onError} />
          ) : (
            <SkillsManager
              skills={p.skills ?? []}
              onChanged={p.onSkillsChanged ?? (() => {})}
              onError={p.onError}
            />
          )}
        </div>
      </div>
    </div>
  )
}
