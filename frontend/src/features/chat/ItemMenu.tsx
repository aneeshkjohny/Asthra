import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { Icon } from '../../Icon'

/**
 * The menu of an entry in the sidebar. It is rendered with position:fixed (measured from the button),
 * so that it is not clipped by the scrollable list and can open past the sidebar's right edge.
 */
export function ItemMenu({ children }: { children: (close: () => void) => ReactNode }) {
  const [pos, setPos] = useState<{ x: number; y: number } | null>(null)
  const close = () => setPos(null)
  const menuRef = useRef<HTMLDivElement>(null)

  // Keep the whole menu on screen, however long it is.
  useLayoutEffect(() => {
    const el = menuRef.current
    if (pos && el) el.style.top = `${Math.max(8, Math.min(pos.y, window.innerHeight - el.offsetHeight - 8))}px`
  })

  useEffect(() => {
    if (!pos) return
    const onScroll = (e: Event) => {
      // The name field scrolls its own text while you type; only the page moving closes the menu.
      if (!(e.target instanceof Element && e.target.closest('.convmenu'))) close()
    }
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') close() }
    window.addEventListener('scroll', onScroll, true)
    window.addEventListener('resize', onScroll)
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('scroll', onScroll, true)
      window.removeEventListener('resize', onScroll)
      window.removeEventListener('keydown', onKey)
    }
  }, [pos])

  return (
    <>
      <button
        className="more"
        title="More"
        aria-label="More"
        onClick={e => {
          e.stopPropagation()
          if (pos) { close(); return }
          const r = e.currentTarget.getBoundingClientRect()
          const W = 224
          let x = r.right + 8
          if (x + W > window.innerWidth) x = Math.max(8, r.left - W - 8)
          let y = r.bottom + 6
          if (y + 260 > window.innerHeight) y = Math.max(8, r.top - 240)
          setPos({ x, y })
        }}
      >
        <Icon name="more" />
      </button>
      {pos && (
        <>
          <div className="convmenu-backdrop" onClick={e => { e.stopPropagation(); close() }} />
          <div ref={menuRef} className="convmenu" style={{ left: pos.x, top: pos.y }} onClick={e => e.stopPropagation()}>
            {children(close)}
          </div>
        </>
      )}
    </>
  )
}

/** The last entry of such a menu. It asks first. */
export function DeleteItem({ label, onDelete }: { label: string; onDelete: () => void }) {
  const [confirming, setConfirming] = useState(false)
  if (!confirming) {
    return (
      <button className="convmenu-item danger" onClick={() => setConfirming(true)}>
        <Icon name="trash" size={16} />
        <span className="convmenu-name">{label}</span>
      </button>
    )
  }
  return (
    <div className="convmenu-confirm">
      <span>Delete for Good?</span>
      <button className="btn btn-danger" onClick={onDelete}>Delete</button>
      <button className="btn btn-ghost" onClick={() => setConfirming(false)}>Cancel</button>
    </div>
  )
}
