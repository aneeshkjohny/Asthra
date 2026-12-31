import { useEffect, useRef, useState } from 'react'
import type { FilmOptions } from '../../api'
import { Icon } from '../../Icon'
import { drawnIn, fileName } from './draw'
import { moments } from './film'
import type { Result } from './useRun'

const FRAMES = 6
const HEIGHT = 120 // of a frame below the video, in points: twice what is shown, for sharp screens

interface Frame { at: number; picture: string }

/** Resolves once the video shows this moment. */
const goTo = (video: HTMLVideoElement, at: number) => new Promise<void>((done, failed) => {
  video.onseeked = () => done()
  video.onerror = () => failed(video.error)
  video.currentTime = at
})

/** Some frames of a video, one after the other, taken from a copy of it that is not shown. */
function useFrames(src: string): Frame[] {
  const [frames, setFrames] = useState<Frame[]>([])
  useEffect(() => {
    let gone = false
    const video = document.createElement('video')
    const canvas = document.createElement('canvas')
    setFrames([])
    video.muted = true
    video.preload = 'auto'
    video.onloadeddata = async () => {
      canvas.height = HEIGHT
      canvas.width = Math.round((HEIGHT * video.videoWidth) / video.videoHeight)
      for (const at of moments(video.duration, FRAMES)) {
        await goTo(video, at)
        if (gone) return
        canvas.getContext('2d')?.drawImage(video, 0, 0, canvas.width, canvas.height)
        const picture = canvas.toDataURL('image/jpeg', 0.8)
        setFrames(all => [...all, { at, picture }])
      }
    }
    video.src = src
    return () => { gone = true; video.removeAttribute('src'); video.load() }
  }, [src])
  return frames
}

function Player({ file, description }: { file: string; description: string }) {
  const src = `/api/uploads/${file}`
  const video = useRef<HTMLVideoElement>(null)
  const frames = useFrames(src)
  const [at, setAt] = useState(0)
  const [broken, setBroken] = useState(false)
  const shown = frames.reduce((last, frame, i) => (frame.at <= at + 0.001 ? i : last), 0)

  function show(moment: number) {
    video.current?.pause()
    if (video.current) video.current.currentTime = moment
    setAt(moment)
  }

  return (
    <div className="dr">
      {broken && <p className="pg-note" role="alert">This browser cannot play the video. Save it to watch it with another program.</p>}
      <video ref={video} className="dr-large" src={src} controls loop playsInline aria-label={description}
        onTimeUpdate={e => setAt(e.currentTarget.currentTime)} onError={() => setBroken(true)} />
      <div className="dr-below">
        {frames.length > 0 && (
          <div className="dr-all fi-frames" role="group" aria-label="Frames">
            {frames.map((frame, i) => (
              <button key={frame.at} aria-label={`Go to ${frame.at.toFixed(1)} Seconds`} aria-pressed={i === shown} onClick={() => show(frame.at)}>
                <img src={frame.picture} alt="" />
              </button>
            ))}
          </div>
        )}
        <a className="btn btn-ghost" href={src} download={fileName(description, 0, 'webm')}><Icon name="download" size={16} />Save Video</a>
      </div>
    </div>
  )
}

/** The video that a model made, with some of its frames below it. */
export function FilmView({ result, description, shape = 'landscape' }: { result: Result; description: string; shape?: FilmOptions['shape'] }) {
  const [file] = drawnIn(result.content)
  if (file) return <Player file={file} description={description} />
  if (result.state === 'stopped') return <p className="pg-wait">Stopped, so there is no video.</p>
  return <div className={`dr-coming film ${shape}`} aria-hidden="true"><span className="spinner" />{result.about}</div>
}
