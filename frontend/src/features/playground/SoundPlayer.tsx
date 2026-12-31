import { useEffect, useRef, useState } from 'react'
import { Icon } from '../../Icon'
import { valuesOf } from './sound'
import { clock, heights, RATE } from './wav'

const BARS = 56

interface Props {
  sound: string
  jump?: { to: number } // a new one plays the sound from there, in seconds
  onAt?: (seconds: number) => void
}

/** A sound that was uploaded: its shape as bars, which can also be dragged over to another moment. */
export function SoundPlayer({ sound, jump, onAt }: Props) {
  const src = `/api/uploads/${sound}`
  const audio = useRef<HTMLAudioElement>(null)
  const [shape, setShape] = useState<{ bars: number[]; seconds: number } | null>(null)
  const [at, setAt] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [missing, setMissing] = useState(false)

  useEffect(() => {
    let gone = false
    setShape(null)
    setMissing(false)
    setAt(0)
    fetch(src).then(r => (r.ok ? r.blob() : Promise.reject(new Error(r.statusText)))).then(valuesOf).then(values => {
      if (!gone) setShape({ bars: heights(values, BARS), seconds: values.length / RATE })
    }).catch(() => { if (!gone) setMissing(true) })
    return () => { gone = true }
  }, [src])

  useEffect(() => { // four times a second, as the browser tells it, is too seldom for a short sound
    if (!playing) return
    let next = requestAnimationFrame(function look() {
      setAt(audio.current?.currentTime ?? 0)
      next = requestAnimationFrame(look)
    })
    return () => cancelAnimationFrame(next)
  }, [playing])

  useEffect(() => { onAt?.(at) }, [at])

  const play = () => void audio.current?.play().catch(() => setMissing(true))

  useEffect(() => {
    if (!jump || !audio.current) return
    audio.current.currentTime = jump.to
    setAt(jump.to)
    play()
  }, [jump])

  /** Only one at a time can be understood. */
  function begins() {
    setPlaying(true)
    for (const other of document.querySelectorAll('audio')) if (other !== audio.current) other.pause()
  }

  if (missing) return <p className="pg-wrong hint" role="alert">This sound is no longer there. Choose it again.</p>

  const seconds = shape?.seconds ?? 0
  return (
    <div className="so-player">
      <audio ref={audio} src={src} onPlay={begins} onPause={() => setPlaying(false)} />
      <button className="btn btn-primary" title={playing ? 'Pause' : 'Play'} aria-label={playing ? 'Pause' : 'Play'} disabled={!shape}
        onClick={() => (playing ? audio.current?.pause() : play())}>
        <Icon name={playing ? 'pause' : 'play'} size={16} />
      </button>
      <div className="so-shape">
        <div className="so-bars" aria-hidden="true">
          {(shape?.bars ?? Array<number>(BARS).fill(0)).map((height, i) => (
            <i key={i} className={seconds && (i + 0.5) / BARS <= at / seconds ? 'heard' : ''} style={{ height: `${Math.max(6, height * 100)}%` }} />
          ))}
        </div>
        <input type="range" aria-label="Position" min={0} max={seconds} step={0.01} value={at} disabled={!shape}
          aria-valuetext={`${clock(at)} of ${clock(seconds)}`}
          onChange={e => { const to = parseFloat(e.target.value); setAt(to); if (audio.current) audio.current.currentTime = to }} />
      </div>
      <span className="so-time">{clock(at)} / {clock(seconds)}</span>
    </div>
  )
}
