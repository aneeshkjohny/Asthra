import type { Fit } from './models'

const LABEL: Record<Fit, string> = { well: 'Runs Well Here', slow: 'Slow Here', no: 'Too Large' }

/** How a model runs on the computer. Nothing if that is not known. */
export function FitBadge({ how }: { how: Fit | null }) {
  return how && <span className={`badge fit-${how}`}>{LABEL[how]}</span>
}
