import type { Device } from '../../api'
import { fit, type Fit } from './models'

const LABEL: Record<Fit, string> = { well: 'Runs Well Here', slow: 'Slow Here', no: 'Too Large' }

/** Whether a model of this size fits the computer. Nothing if that is not known. */
export function FitBadge({ size, device }: { size: number; device: Device | null }) {
  const how = fit(size, device)
  return how && <span className={`badge fit-${how}`}>{LABEL[how]}</span>
}
