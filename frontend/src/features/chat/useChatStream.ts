import { useRef, useState, type Dispatch, type MutableRefObject, type SetStateAction } from 'react'
import { api, type Message, type Settings, type Source, type Stats, type ToolCall } from '../../api'
import type { PendingFile } from './Composer'
import { attachmentsOf } from '../../util'

interface OpenChat {
  messages: Message[]
  setMessages: Dispatch<SetStateAction<Message[]>>
  loadedConv: MutableRefObject<string | null> // the chat these messages are from
  model: string
  settings: Settings
  caps: string[]
  canThink: boolean
  /** The chat to send to, created if there is none yet. Null if nothing can be sent. */
  openChat: () => Promise<string | null>
  onSend: () => void
  onReplace: () => void // the last question and its reply are about to go
  refreshConversations: () => Promise<void>
  setToast: (message: string) => void
}

/** Sending a message and following its reply, also when another chat is opened meanwhile. */
export function useChatStream({
  messages, setMessages, loadedConv, model, settings, caps, canThink,
  openChat, onSend, onReplace, refreshConversations, setToast,
}: OpenChat) {
  const [progress, setProgress] = useState('') // what the server is doing before the reply starts
  const [warnings, setWarnings] = useState<{ chat: string; items: string[] } | null>(null)
  // "Edit" brings the last question back to the composer. It is replaced only when sent again.
  const [editing, setEditing] = useState<Record<string, string>>({}) // chat id -> message id
  const [editRequest, setEditRequest] = useState<{ chat: string; text: string; files: PendingFile[] } | null>(null)
  const [replyIn, setReplyIn] = useState<string | null>(null) // the chat whose reply is being written
  const [stats, setStats] = useState<Stats | null>(null)
  const replyRef = useRef<{ chat: string; connection: AbortController } | null>(null) // being written
  const streaming = replyIn !== null && messages[0]?.conversation_id === replyIn // it is on screen

  /** The server ends the reply, and with it the stream. If it cannot be reached, hang up. */
  function stopStreaming() {
    const reply = replyRef.current
    if (reply) api.stopReply(reply.chat).catch(() => reply.connection.abort())
  }

  function stopEditing(chat: string) {
    setEditing(({ [chat]: _, ...others }) => others)
  }

  function editMessage(msg: Message) {
    const chat = msg.conversation_id
    setEditRequest({ chat, text: msg.content, files: attachmentsOf(msg).map(f => ({ ...f, uploading: false })) })
    setEditing(e => ({ ...e, [chat]: msg.id }))
  }

  // With `regenerate`, the last message is answered again and the new reply replaces the old one.
  async function send(text: string, files: PendingFile[], regenerate = false) {
    const textToSend = text.trim()
    if (!regenerate && !textToSend && files.length === 0) return

    const chat = await openChat()
    if (!chat) return false // nothing was sent: the composer puts the text back

    const onScreen = () => loadedConv.current === chat // another one may be opened meanwhile

    // Replacing the last question: the server removes it and its reply when it takes the new one.
    const replacing = regenerate ? undefined : editing[chat]
    const before = messages
    let kept = messages
    if (replacing) {
      stopEditing(chat)
      onReplace()
      const at = messages.findIndex(m => m.id === replacing)
      if (at >= 0) kept = messages.slice(0, at)
    }

    // On screen at once, before the server has saved it.
    const userMsg: Message = {
      id: 'tmp-' + Date.now(),
      conversation_id: chat,
      role: 'user',
      content: textToSend,
      attachments: files,
      images: files.filter(f => f.kind === 'image').map(f => f.name),
      created_at: new Date().toISOString(),
    }
    onSend()
    setMessages(regenerate
      ? messages.filter((m, i) => !(i === messages.length - 1 && m.role === 'assistant'))
      : [...kept, userMsg])
    setStats(null)
    setProgress('')
    setWarnings(null)
    setReplyIn(chat)

    let acc = ''
    let accThink = ''
    const accTools: ToolCall[] = []
    let sources: Source[] = []
    let failed = ''

    const showReply = () => {
      const reply = { content: acc, thinking: accThink || undefined, tools: accTools.length ? [...accTools] : undefined, sources }
      setMessages(prev => {
        const last = prev[prev.length - 1]
        if (last && last.id === 'streaming') {
          return [...prev.slice(0, -1), { ...last, ...reply }]
        }
        return [...prev, {
          id: 'streaming', conversation_id: chat, role: 'assistant',
          images: [], created_at: new Date().toISOString(), ...reply,
        }]
      })
    }

    const connection = new AbortController()
    replyRef.current = { chat, connection }
    const finish = () => { // by now, another chat may be getting a reply
      setReplyIn(current => (current === chat ? null : current))
      if (replyRef.current?.connection === connection) replyRef.current = null
      if (onScreen()) setProgress('')
    }

    try {
      await api.turn(
        chat,
        {
          ...(regenerate ? { regenerate } : {
            content: textToSend,
            attachments: files.map(({ id, name, kind, mime, size, url }) => ({ id, name, kind, mime, size, url })),
            replaces: replacing,
          }),
          model,
          think: canThink && (settings.think ?? false),
          tools: caps.includes('tools'),
        },
        event => {
          if (event.type === 'warning') {
            setWarnings(w => ({ chat, items: [...(w?.chat === chat ? w.items : []), event.text] }))
          } else if (event.type === 'error') {
            failed = event.code
            setToast(`Error: ${event.text}`)
          } else if (event.type === 'tool') {
            accTools.push({ name: event.name, args: event.args, result: event.result })
          } else if (event.type === 'sources') {
            sources = event.files
          } else if (event.type === 'thinking') {
            accThink += event.text
          } else if (event.type === 'delta') {
            acc += event.text
          }
          if (!onScreen()) return
          if (event.type === 'status') setProgress(event.text)
          if (event.type === 'done') setStats(event.stats ?? null)
          if (event.type === 'tool' || event.type === 'thinking' || event.type === 'delta') showReply()
        },
        connection.signal,
      )
    } catch (e: any) {
      // The server did not take the message, so nothing has changed: the composer puts the text back.
      setToast(`Error: ${e.message}`)
      if (onScreen()) setMessages(before)
      if (replacing) setEditing(others => ({ ...others, [chat]: replacing }))
      finish()
      return false
    }

    // Show what was saved. If that is not possible, what is on the screen stays there, but a
    // new reply that failed gives way to the old one.
    let saved: Message[] | null = null
    if (failed !== 'not_saved') {
      try {
        saved = (await api.conversation(chat)).messages ?? []
        await refreshConversations()
      } catch { /* the message about the reply says enough */ }
    }
    if (onScreen()) {
      setMessages(prev => saved
        ?? (failed && regenerate ? before : prev.map(m => (m.id === 'streaming' ? { ...m, id: 'assistant-' + Date.now() } : m))))
    }
    finish()
  }

  async function regenerate() {
    if (!messages.some(m => m.role === 'user')) return
    await send('', [], true)
  }

  return {
    streaming, progress, stats, setStats, warnings, dismissWarnings: () => setWarnings(null),
    editing, editRequest, editMessage, stopEditing, send, regenerate, stopStreaming,
  }
}
