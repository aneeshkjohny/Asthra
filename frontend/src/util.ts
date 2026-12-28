// Small shared UI helpers.
import type { Attachment, Message } from './api'

/** A message's files. Chats from old versions only stored the names of images. */
export function attachmentsOf(msg: Message): Attachment[] {
  if (msg.attachments && msg.attachments.length) return msg.attachments
  return (msg.images || []).map(n => ({ name: n, kind: 'image', url: `/api/uploads/${n}` }))
}

export const KIND_ICON: Record<string, string> = {
  image: '🖼️',
  text: '📄',
  code: '💻',
  data: '📊',
  pdf: '📕',
  office: '📎',
  file: '📎',
}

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
