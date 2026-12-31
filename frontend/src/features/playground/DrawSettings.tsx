import type { DrawOptions } from '../../api'
import { Numbers, Shape, StepsAndSeed } from './StepsAndSeed'

interface Props {
  options: DrawOptions
  usual: string // the number of steps of these models, if it is known
  onChange: (options: DrawOptions) => void
}

export function DrawSettings({ options, usual, onChange }: Props) {
  return (
    <>
      <Shape shape={options.shape} onChange={shape => onChange({ ...options, shape })} />
      <Numbers label="Pictures" numbers={[1, 2, 3, 4]} chosen={options.count} onChange={count => onChange({ ...options, count })} />
      <StepsAndSeed options={options} usual={usual} makes="picture" onChange={part => onChange({ ...options, ...part })} />
    </>
  )
}
