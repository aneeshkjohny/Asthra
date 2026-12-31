// Small shared UI helpers.
import type { Attachment, Message, Model, Source } from './api'
import type { IconName } from './Icon'

/** A message's files. Chats from old versions only stored the names of images. */
export function attachmentsOf(msg: Message): Attachment[] {
  if (msg.attachments && msg.attachments.length) return msg.attachments
  return (msg.images || []).map(n => ({ name: n, kind: 'image', url: `/api/uploads/${n}` }))
}

export const KIND_ICON: Record<Attachment['kind'], IconName> = {
  image: 'image',
  text: 'text',
  code: 'code',
  data: 'table',
  pdf: 'text',
  office: 'text',
  file: 'file',
}

const ABILITIES: [capability: string, shown: string][] = [
  ['completion', 'Chat'], ['vision', 'pictures'], ['tools', 'tools'], ['thinking', 'thinking'],
  ['embedding', 'Compares texts, not for chatting'],
  ['pictures', 'Makes pictures'], ['video', 'Makes video'],
  ['detect', 'Detects objects'], ['outline', 'Outlines objects'], ['depth', 'Estimates depth'],
  ['transcribe', 'Transcribes speech'],
]

/** Such a model answers with nonsense when it is asked anything else. */
export const readsPages = (m: Pick<Model, 'capabilities'>) => m.capabilities.includes('ocr')

/** In the same order, but with those that only read pages at the end. */
export function chatFirst<T extends Pick<Model, 'capabilities'>>(models: T[]): T[] {
  return [...models.filter(m => !readsPages(m)), ...models.filter(readsPages)]
}

/** The size of a model and what it can do. An old Ollama does not say the latter. */
export function describeModel(m: Pick<Model, 'parameter_size' | 'capabilities'>): string {
  const can = ABILITIES.filter(([capability]) => m.capabilities.includes(capability)).map(([, shown]) => shown).join(', ')
  return [m.parameter_size, readsPages(m) ? 'Reads scanned pages, not for chatting' : can].filter(Boolean).join(' · ')
}

/** Without where a model is from, if that is Hugging Face: there is not always room for it. */
export const shortName = (name: string) => name.replace(/^hf\.co\/[^/]+\//, '')

export function fmtBytes(n?: number): string {
  if (n == null) return ''
  const units = ['B', 'KB', 'MB', 'GB']
  let i = 0
  let v = n
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024
    i++
  }
  return `${v.toFixed(v >= 10 || i === 0 ? 0 : 1)} ${units[i]}`
}

/** Numbers as people write them: 1–3, 12, 47 */
function ranges(numbers: number[]): string {
  const runs: number[][] = []
  for (const n of numbers) {
    const run = runs[runs.length - 1]
    if (run && run[run.length - 1] === n - 1) run.push(n)
    else runs.push([n])
  }
  return runs.map(run => (run.length > 2 ? `${run[0]}–${run[run.length - 1]}` : run.join(', '))).join(', ')
}

/** Which parts of long files the model was given. */
export function describeSources(sources: Source[]): string {
  const used = sources.filter(s => s.parts > 0).map(({ name, pages, parts, of }) => {
    if (parts === of) return `${name} (all)`
    if (!pages.length) return `${name} (${parts} of ${of} parts)`
    return `${name} (page${pages.length > 1 ? 's' : ''} ${ranges(pages)})`
  })
  const unused = sources.filter(s => s.parts === 0).map(s => s.name)
  const rest = !unused.length ? '' : 'nothing from ' + (unused.length > 3 ? `${unused.length} other files` : unused.join(', '))
  return [used.join(', '), rest].filter(Boolean).join('; ')
}
