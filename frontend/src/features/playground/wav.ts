/** Sound as models for speech want it: one channel, 16,000 values a second. backend/app/sound.py takes nothing else. */
export const RATE = 16_000
export const LONGEST = 30 * 60 // seconds

const HEAD = 44 // bytes

/** One channel from all of them. */
export function mixed(channels: Float32Array<ArrayBuffer>[]): Float32Array<ArrayBuffer> {
  const [first] = channels
  if (first && channels.length === 1) return first
  const one = new Float32Array(first?.length ?? 0)
  for (const channel of channels) channel.forEach((value, i) => { one[i]! += value / channels.length })
  return one
}

/** A WAV file with 16 bits for each value. */
export function toWav(values: Float32Array): ArrayBuffer {
  const file = new ArrayBuffer(HEAD + 2 * values.length)
  const view = new DataView(file)
  const word = (at: number, text: string) => [...text].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)))
  word(0, 'RIFF')
  view.setUint32(4, file.byteLength - 8, true)
  word(8, 'WAVE')
  word(12, 'fmt ')
  view.setUint32(16, 16, true) // the size of what describes the values
  view.setUint16(20, 1, true) // whole numbers
  view.setUint16(22, 1, true) // channels
  view.setUint32(24, RATE, true)
  view.setUint32(28, 2 * RATE, true) // bytes a second
  view.setUint16(32, 2, true) // bytes for each value
  view.setUint16(34, 16, true) // bits
  word(36, 'data')
  view.setUint32(40, 2 * values.length, true)
  values.forEach((value, i) => {
    const within = Math.max(-1, Math.min(1, value))
    view.setInt16(HEAD + 2 * i, Math.round(within * (within < 0 ? 32768 : 32767)), true)
  })
  return file
}

/** How high each of `count` bars is that show the sound, from 0 to 1. */
export function heights(values: Float32Array, count: number): number[] {
  const loudest = Array.from({ length: count }, (_, bar) => {
    let most = 0
    const end = Math.floor(((bar + 1) * values.length) / count)
    for (let i = Math.floor((bar * values.length) / count); i < end; i++) most = Math.max(most, Math.abs(values[i]!))
    return most
  })
  const most = Math.max(...loudest)
  return most ? loudest.map(h => h / most) : loudest
}

/** 75 -> "1:15" */
export const clock = (seconds: number): string => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`
