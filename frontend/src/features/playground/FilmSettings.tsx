import { useEffect, useState } from 'react'
import { api, type FilmOptions, type FilmTime, type Model } from '../../api'
import { usualSteps } from './draw'
import { aboutHowLong, expected } from './film'
import { Numbers, Shape, StepsAndSeed } from './StepsAndSeed'

interface Props {
  options: FilmOptions
  models: Model[] // those that it is for
  onChange: (options: FilmOptions) => void
}

export function FilmSettings({ options, models, onChange }: Props) {
  return (
    <>
      <Shape shape={options.shape} onChange={shape => onChange({ ...options, shape })} />
      <Numbers label="Length" numbers={[1, 2, 3, 4, 5]} unit=" s" chosen={options.seconds} onChange={seconds => onChange({ ...options, seconds })} />
      <StepsAndSeed options={options} usual={usualSteps(models)} makes="video" onChange={part => onChange({ ...options, ...part })} />
    </>
  )
}

/** How long it will take, before it starts. `saved` changes when there is another video to go by. */
export function HowLong({ options: { seconds, steps }, models, saved }: { options: FilmOptions; models: Model[]; saved: string | null }) {
  const [times, setTimes] = useState<FilmTime[] | null>(null)
  useEffect(() => { api.filmTimes().then(setTimes, () => {}) }, [saved]) // without an answer, nothing is said
  if (!times || !models.length) return null

  const each = models.map(m => expected(times, m.name, seconds, steps ?? m.steps ?? 1))
  const known = each.filter(t => t !== null)
  return (
    <p className="hint">
      {known.length < each.length
        ? 'It is not known how long this takes, because there is no earlier video to go by. It can be many minutes.'
        : `This takes about ${aboutHowLong(known.reduce((a, b) => a + b, 0))}, going by your earlier videos.`}
    </p>
  )
}
