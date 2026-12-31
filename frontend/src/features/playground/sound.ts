import { LONGEST, mixed, RATE } from './wav'

/** The values of a sound that the browser can play, in one channel and at 16,000 a second. */
export async function valuesOf(sound: Blob): Promise<Float32Array<ArrayBuffer>> {
  // It converts to the rate of its context.
  const read = await new OfflineAudioContext(1, 1, RATE).decodeAudioData(await sound.arrayBuffer())
  return mixed(Array.from({ length: read.numberOfChannels }, (_, i) => read.getChannelData(i)))
}

/** How many seconds a file has, without reading all of it. Null if the browser cannot say. */
function lengthOf(file: Blob): Promise<number | null> {
  return new Promise(done => {
    const audio = new Audio()
    const address = URL.createObjectURL(file)
    const end = (seconds: number | null) => { URL.revokeObjectURL(address); done(seconds) }
    audio.onloadedmetadata = () => end(Number.isFinite(audio.duration) ? audio.duration : null)
    audio.onerror = () => end(null)
    audio.preload = 'metadata'
    audio.src = address
  })
}

/** The same for a file from anywhere, or for a recording, whose end is cut off if it is too long. Rejects with a
 * sentence that says why not. */
export async function readSound(file: Blob, recorded = false): Promise<Float32Array<ArrayBuffer>> {
  if ((await lengthOf(file) ?? 0) > LONGEST) { // reading it could take too much memory
    throw new Error(`This is longer than ${LONGEST / 60} minutes. Choose a shorter one.`)
  }
  const values = await valuesOf(file).catch(() => {
    throw new Error('This browser cannot read this file. Choose an MP3, M4A, OGG, FLAC or WAV file.')
  })
  if (!values.length) throw new Error('There is no sound in this.')
  return recorded ? values.slice(0, LONGEST * RATE) : values // the server refuses what is too long
}
