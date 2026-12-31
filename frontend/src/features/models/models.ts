import type { Device, Download, KeptModel, Model, ModelVersion, OnnxModel, PictureModel, PictureModels, SpeechModels } from '../../api'
import { describeModel, fmtBytes } from '../../util'

/** "1.2 GB of 2.0 GB, about 5 minutes left" */
export function progress(d: Pick<Download, 'done' | 'total' | 'left'>): string {
  if (!d.total) return 'Starting…'
  if (d.done >= d.total) return 'Checking the file. This can take a few minutes.'
  return `${fmtBytes(d.done)} of ${fmtBytes(d.total)}${d.left == null ? '' : `, ${timeLeft(d.left)} left`}`
}

function timeLeft(seconds: number): string {
  if (seconds < 60) return 'less than a minute'
  const minutes = Math.round(seconds / 60)
  if (minutes < 100) return `about ${minutes} minute${minutes === 1 ? '' : 's'}`
  return `about ${Math.round(minutes / 60)} hours`
}

/** A name for the model in a file: "My Model (v2).Q4_K_M.gguf" -> "my-model-v2.q4_k_m" */
export function nameFor(file: string): string {
  return file.toLowerCase().replace(/\.(gguf|onnx)$/, '').replace(/[^a-z0-9._]+/g, '-')
    .replace(/-*([._])-*/g, '$1').replace(/^[^a-z0-9]+|[^a-z0-9]+$/g, '').slice(0, 80)
}

export const isOnnxFile = (file: string) => /\.onnx$/i.test(file)

export const isOnnx = (m: Model): m is OnnxModel => m.program === 'onnx'

export const makesPictures = (m: Pick<Model, 'capabilities'>) => m.capabilities.some(can => can === 'pictures' || can === 'video')

/** Those that can be used, as the playground offers them. */
export const usable = (models: PictureModel[]): Model[] => models.filter(m => m.installed).map(m => ({
  name: m.name, size: m.size, family: '', parameter_size: m.kind, quantization: '', capabilities: [m.makes], program: 'sd', steps: m.steps,
}))

/** The same for speech. */
export const usableForSpeech = ({ models, lacking }: SpeechModels): Model[] => models.filter(m => m.installed && !lacking).map(m => ({
  name: m.name, size: m.size, family: '', parameter_size: '', quantization: '', capabilities: ['transcribe'], program: 'onnx',
}))

/** What stands in the way of using them, or nothing. */
export const whyNotReady = ({ ready, lacking }: PictureModels): string => ready ? ''
  : `Making pictures and video needs the program stable-diffusion.cpp. ${lacking || 'Download it in the settings, under Models.'}`

/** What an ONNX model can be for. */
export const ONNX_USES = [
  { id: 'detect', name: 'Detect Objects' },
  { id: 'outline', name: 'Outline Objects' },
  { id: 'depth', name: 'Estimate Depth' },
]

/** The names on the lines of a text. An empty line between two names is a kind without a name. */
export function namesIn(text: string): string[] {
  const names = text.split('\n').map(line => line.trim())
  while (names.length && !names[names.length - 1]) names.pop()
  return names
}

/** "Detects objects of 80 kinds · ONNX" */
export function describeOnnx(m: OnnxModel): string {
  const does = describeModel(m)
  const kinds = m.kinds || m.names.length
  const of = kinds && !m.capabilities.includes('depth') ? ` of ${kinds} kind${kinds === 1 ? '' : 's'}` : ''
  return `${does ? does + of : 'Say what it does before you use it'} · ONNX`
}

/** Whether two names mean the same model: Ollama adds ":latest" to one without a version. */
export function sameModel(a: string, b: string): boolean {
  const full = (name: string) => (/:[^/]*$/.test(name) ? name : `${name}:latest`).toLowerCase()
  return full(a) === full(b)
}

/** "2.5 GB to download, 2.3 GB are there": from a download that was stopped, or of another model. */
export function whatIsMissing(m: Pick<KeptModel, 'size' | 'missing' | 'installed'>): string {
  if (m.installed) return fmtBytes(m.size)
  const there = m.size - m.missing
  return `${fmtBytes(m.missing)} to download${there ? `, ${fmtBytes(there)} are already there` : ''}`
}

const GB = 1024 ** 3

/** How much memory a model takes while it runs: its file, and what it keeps in mind of a chat. */
export const memoryFor = (size: number) => size * 1.1 + GB

export type Fit = 'well' | 'slow' | 'no'

/** How a model of this size runs on a computer, or null if that is not known. */
export function fit(size: number, device: Device | null): Fit | null {
  return size ? fitsInto(memoryFor(size), device, cards => cards.reduce((sum, card) => sum + card, 0)) : null
}

/** The same for a model that makes pictures, from the memory that it needs. It cannot use two cards together. */
export function fitOfPictures(memory: number, device: Device | null): Fit | null {
  return fitsInto(memory, device, cards => Math.max(0, ...cards))
}

/** The same for a model for speech, which runs on the processor. Its versions need several times their size while they load. */
export const memoryForSpeech = (size: number) => size * 3.5 + 0.4 * GB

export const fitOfSpeech = (size: number, device: Device | null): Fit | null =>
  device?.memory ? (memoryForSpeech(size) <= device.memory * 0.8 ? 'well' : 'no') : null

function fitsInto(need: number, device: Device | null, usable: (cards: number[]) => number): Fit | null {
  if (!device?.memory) return null
  const main = device.memory * 0.8 // the rest is for the system and other programs
  const fast = device.shared ? device.memory * 0.7 : usable(device.cards.map(card => card.memory))
  if (need <= fast) return 'well'
  return need <= (device.shared ? main : fast + main) ? 'slow' : 'no'
}

/** The size of the usual version (Q4_K_M) of a model, from the number of its parameters. */
export const usualSize = (parameters: number) => parameters * 0.61

/** Versions with one or two bits for each number: they fit almost anywhere, but answer badly. */
const ROUGH = /^(UD-)?(I?Q[12]|TQ)/i

/** The version to offer first: the usual one, unless only a smaller one runs well. */
export function bestVersion(versions: ModelVersion[], runs: (size: number) => Fit | null): ModelVersion | undefined {
  const usual = versions.find(v => v.balanced) ?? versions[0]
  if (!usual || runs(usual.size) === 'well') return usual
  const smaller = versions.filter(v => v.size < usual.size && !ROUGH.test(v.label)) // smallest first
  const largest = (how: Fit) => smaller.filter(v => runs(v.size) === how).pop()
  return largest('well') ?? (runs(usual.size) === 'no' ? largest('slow') : undefined) ?? usual
}

/** "30.5B" as Ollama writes it */
export function parameterSize(parameters: number): string {
  if (!parameters) return ''
  return parameters >= 1e9 ? `${(parameters / 1e9).toFixed(1)}B` : `${Math.round(parameters / 1e6)}M`
}

/** "NVIDIA RTX A5000 (24 GB), 126 GB of memory" */
export function describeDevice(device: Device): string {
  const memory = `${fmtBytes(device.memory)} of memory`
  if (device.shared) return `${memory}, shared with the graphics`
  return [...device.cards.map(card => `${card.name} (${fmtBytes(card.memory)})`), memory].join(', ')
}
