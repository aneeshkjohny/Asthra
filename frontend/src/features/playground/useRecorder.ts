import { useEffect, useRef, useState } from 'react'
import { LONGEST } from './wav'

/** Recording from the microphone. `seconds` is how long it has been recording, and null while it is not. */
export function useRecorder(onRecorded: (sound: Blob) => void, onError: (message: string) => void) {
  const [seconds, setSeconds] = useState<number | null>(null)
  const recorder = useRef<MediaRecorder | null>(null)
  const asking = useRef(false)
  const gone = useRef(false)

  const stop = () => { if (recorder.current?.state === 'recording') recorder.current.stop() }

  useEffect(() => {
    gone.current = false
    return () => { gone.current = true; stop() }
  }, [])

  const recording = seconds !== null
  useEffect(() => {
    if (!recording) return
    const began = Date.now()
    const next = setInterval(() => { // seldom, if the page is in the background
      const now = (Date.now() - began) / 1000
      setSeconds(now)
      if (now >= LONGEST) stop()
    }, 500)
    return () => clearInterval(next)
  }, [recording])

  async function start() {
    if (asking.current || recorder.current) return
    asking.current = true
    try {
      const microphone = await navigator.mediaDevices.getUserMedia({ audio: true })
      const turnOff = () => microphone.getTracks().forEach(track => track.stop()) // or the browser shows that it is on
      if (gone.current) return turnOff()
      const parts: Blob[] = []
      const now = (recorder.current = new MediaRecorder(microphone))
      now.ondataavailable = e => { parts.push(e.data) }
      now.onstop = () => {
        turnOff()
        recorder.current = null
        if (gone.current) return
        setSeconds(null)
        onRecorded(new Blob(parts, { type: now.mimeType }))
      }
      now.start()
      setSeconds(0)
    } catch (e) {
      const why = e instanceof DOMException && e.name === 'NotAllowedError' ? 'Asthra may not use the microphone. Allow it in the browser'
        : e instanceof DOMException && e.name === 'NotFoundError' ? 'There is no microphone. Connect one'
        : 'The microphone could not be used. Try again'
      onError(`${why}, or open a file.`)
    } finally {
      asking.current = false
    }
  }

  return { seconds, start, stop }
}
