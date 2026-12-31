import { useEffect, useState } from 'react'
import type { Model, OnnxModel, PictureModels, Skill, SpeechModels } from '../../api'
import type { Look } from '../../useTheme'
import { Icon } from '../../Icon'
import { AppearanceSettings } from './AppearanceSettings'
import { DataSettings } from './DataSettings'
import { ModelsSettings } from '../models/ModelsSettings'
import type { Downloads } from '../models/useDownloads'
import { SkillsManager } from '../skills/SkillsManager'
import { useDialog } from '../../useDialog'

const TABS = { look: 'Appearance', models: 'Models', skills: 'Skills', data: 'Data' }

export type Tab = keyof typeof TABS

interface Props {
  onClose: () => void
  look: Look
  initialTab: Tab
  skills: Skill[]
  onSkillsChanged: () => void
  models: Model[]
  onnxModels: OnnxModel[]
  pictureModels: PictureModels
  speechModels: SpeechModels
  onKeptModels: () => void
  modelsReachable: boolean
  elsewhere: string
  arriving: Downloads
  onModelsChanged: () => void
  onError: (msg: string) => void
}

/** What counts for the whole app. What counts for one chat is in ChatSettings. */
export function SettingsModal(p: Props) {
  const [tab, setTab] = useState<Tab>(p.initialTab)
  const dialogRef = useDialog<HTMLDivElement>()

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') p.onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [p.onClose])

  return (
    <div className="overlay centred" onClick={e => e.target === e.currentTarget && p.onClose()}>
      <div className="modal app-settings" ref={dialogRef} tabIndex={-1} role="dialog" aria-modal="true" aria-label="Settings">
        <div className="modal-head">
          <h2>Settings</h2>
          <button className="icon-btn" onClick={p.onClose} aria-label="Close"><Icon name="close" /></button>
        </div>
        <p className="modal-about">For all of Asthra. Each chat has its own settings, at the top beside the model.</p>
        <div className="modal-tabs">
          {(Object.keys(TABS) as Tab[]).map(id => (
            <button key={id} className={`tab ${tab === id ? 'on' : ''}`} aria-pressed={tab === id} onClick={() => setTab(id)}>{TABS[id]}</button>
          ))}
        </div>
        <div className="modal-body" key={tab}>
          {tab === 'look' && <AppearanceSettings look={p.look} />}
          {tab === 'skills' && <SkillsManager skills={p.skills} onChanged={p.onSkillsChanged} onError={p.onError} />}
          {tab === 'models' && (
            <ModelsSettings models={p.models} onnx={p.onnxModels} pictures={p.pictureModels} speech={p.speechModels} onKept={p.onKeptModels} reachable={p.modelsReachable} elsewhere={p.elsewhere} arriving={p.arriving}
              onChanged={p.onModelsChanged} onError={p.onError} />
          )}
          {tab === 'data' && <DataSettings onError={p.onError} />}
        </div>
      </div>
    </div>
  )
}
