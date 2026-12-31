import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import type { Model } from '../../api'
import { Icon, type IconName } from '../../Icon'
import { describeModel, readsPages, shortName } from '../../util'

interface Props {
  models: Model[]
  model: string // may no longer be installed: a chat keeps the one it was made with
  reachable: boolean
  icon?: IconName
  disabled?: boolean
  onPick: (model: Model) => void
  onAdd: () => void
}

export function ModelMenu({ models, model, reachable, icon = 'chat', disabled, onPick, onAdd }: Props) {
  const [open, setOpen] = useState(false)
  const buttonRef = useRef<HTMLButtonElement>(null)
  const menuRef = useRef<HTMLDivElement>(null)
  const items = () => Array.from(menuRef.current?.querySelectorAll<HTMLButtonElement>('[role^=menuitem]') ?? [])

  useEffect(() => {
    if (open) (items().find(i => i.getAttribute('aria-checked') === 'true') ?? items()[0] ?? menuRef.current)?.focus()
  }, [open])

  function close() {
    setOpen(false)
    buttonRef.current?.focus()
  }

  function onKey(e: KeyboardEvent) {
    e.stopPropagation() // here, a letter looks for a model: "n" must not start a new chat
    const all = items()
    const at = all.indexOf(document.activeElement as HTMLButtonElement)
    const go = (to: number) => { e.preventDefault(); all[(to + all.length) % all.length]?.focus() }
    if (e.key === 'Escape') close()
    else if (e.key === 'Tab') setOpen(false)
    else if (e.key === 'ArrowDown') go(at + 1)
    else if (e.key === 'ArrowUp') go(at < 0 ? -1 : at - 1)
    else if (e.key === 'Home') go(0)
    else if (e.key === 'End') go(-1)
    else if (e.key.length === 1 && e.key !== ' ' && !e.ctrlKey && !e.metaKey && !e.altKey) {
      const next = [...models.keys()].map(i => (at + 1 + i) % models.length)
        .find(i => models[i]!.name.toLowerCase().startsWith(e.key.toLowerCase()))
      if (next !== undefined) go(next)
    }
  }

  return (
    <div className="model-wrap">
      <button ref={buttonRef} className="model-btn" aria-label={`Model: ${model || 'No Model'}`} title={model || undefined}
        aria-haspopup="menu" aria-expanded={open} disabled={disabled} onClick={() => setOpen(o => !o)}>
        <span className={`dot ${reachable && model ? '' : 'off'}`} />
        <span className="model-name">{shortName(model) || 'No Model'}</span>
        <Icon name="down" size={16} />
      </button>
      {open && (
        <>
          <div className="popover-backdrop" onClick={() => setOpen(false)} />
          <div ref={menuRef} className="model-menu" role="menu" aria-label="Models" tabIndex={-1} onKeyDown={onKey}>
            {models.length === 0 && <div className="model-none">No models found</div>}
            {models.map(m => (
              <button key={m.name} role="menuitemradio" aria-checked={m.name === model} tabIndex={-1}
                onClick={() => { onPick(m); close() }}>
                <Icon name={readsPages(m) ? 'text' : icon} />
                <span className="model-text">
                  <span className="model-name">{m.name}</span>
                  <span className="model-about">{describeModel(m)}</span>
                </span>
                {m.name === model && <Icon name="check" size={16} />}
              </button>
            ))}
            <button role="menuitem" className="model-add" tabIndex={-1} onClick={() => { close(); onAdd() }}>
              <Icon name="plus" />Add Models…
            </button>
          </div>
        </>
      )}
    </div>
  )
}
