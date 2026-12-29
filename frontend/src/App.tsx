import { Fragment, useCallback, useEffect, useRef, useState } from 'react'
import { api, type DataInfo, type Conversation, type Message, type Model, type Settings, type ChatChunk, type Skill, type ToolCall, type SearchResult, type Project } from './api'
import { Sidebar } from './components/Sidebar'
import { Message as MessageView } from './components/Message'
import { Composer, type PendingFile } from './components/Composer'
import { SettingsModal, type Tab as SettingsTab } from './components/Settings'
import { ProjectsManager } from './components/ProjectsManager'
import { ArtifactPane } from './components/ArtifactPane'
import { extractArtifact, type Artifact } from './artifact'
import { attachmentsOf } from './util'

const SUGGESTIONS = [
  { icon: '✎', text: 'Explain a concept in simple terms' },
  { icon: '◆', text: 'Build me a small interactive HTML page or chart' },
  { icon: '⌘', text: 'Help me write and debug some code' },
  { icon: '⇄', text: 'Summarize or rewrite a piece of text' },
]

/** What the model did not get to read. Stays until dismissed or the next message. */
function ReplyWarnings({ items, onDismiss }: { items: string[]; onDismiss: () => void }) {
  return (
    <div className="reply-warnings" role="alert">
      <ul>{items.map(item => <li key={item}>{item}</li>)}</ul>
      <button onClick={onDismiss} title="Dismiss" aria-label="Dismiss warnings">✕</button>
    </div>
  )
}

function ExportMenu({ convId, title }: { convId: string; title: string }) {
  const [open, setOpen] = useState(false)
  const go = (fmt: 'md' | 'html') => {
    window.location.href = api.exportUrl(convId, fmt)
    setOpen(false)
  }
  return (
    <div className="export-wrap">
      <button className="hamburger export-btn" onClick={() => setOpen(o => !o)} title="Export conversation" aria-label="Export conversation">
        ⤓
      </button>
      {open && (
        <>
          <div className="popover-backdrop" onClick={() => setOpen(false)} />
          <div className="export-menu">
            <div className="export-menu-label">{title}</div>
            <button onClick={() => go('md')}>⭳ Markdown (.md)</button>
            <button onClick={() => go('html')}>⭳ HTML (.html)</button>
          </div>
        </>
      )}
    </div>
  )
}

/** Matches the `max-width: 720px` rule in styles.css, where the sidebar overlays the page. */
const isNarrow = () => window.innerWidth <= 720

export default function App() {
  const [models, setModels] = useState<Model[]>([])
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeId, setActiveId] = useState<string | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [settings, setSettings] = useState<Settings>({})
  const [skills, setSkills] = useState<Skill[]>([])
  const [pinned, setPinned] = useState<string[]>([])
  const [settingsTab, setSettingsTab] = useState<SettingsTab>('prefs')
  const [artifact, setArtifact] = useState<{ msgId: string; a: Artifact } | null>(null)
  const [model, setModel] = useState<string>('')
  const [theme, setTheme] = useState<'light' | 'dark'>(() => (localStorage.getItem('asthra-theme') as 'light' | 'dark') || 'light')
  const [sidebarCollapsed, setSidebarCollapsed] = useState(isNarrow)
  const [progress, setProgress] = useState('') // what the server is doing before the reply starts
  const [warnings, setWarnings] = useState<{ chat: string; items: string[] } | null>(null)
  // "Edit" brings the last question back to the composer. It is replaced only when sent again.
  const [editing, setEditing] = useState<Record<string, string>>({}) // chat id -> message id
  const [editRequest, setEditRequest] = useState<{ chat: string; text: string; files: PendingFile[] } | null>(null)
  const [streaming, setStreaming] = useState(false)
  const [stats, setStats] = useState<ChatChunk['stats'] | null>(null)
  const [showSettings, setShowSettings] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [modelsError, setModelsError] = useState<string | null>(null)
  const [ollamaWarning, setOllamaWarning] = useState<string | null>(null)
  const [dataInfo, setDataInfo] = useState<DataInfo | null>(null) // where the models are, among others
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState<SearchResult[]>([])
  const [projects, setProjects] = useState<Project[]>([])
  const [showProjects, setShowProjects] = useState(false)
  const [projectsInitialId, setProjectsInitialId] = useState<string | null>(null)
  const [newChatProjectId, setNewChatProjectId] = useState<string | null>(null)
  const abortRef = useRef<AbortController | null>(null)
  const wrapRef = useRef<HTMLDivElement>(null)
  const stickToBottom = useRef(true) // false while the reader is scrolled up
  const loadedConv = useRef<string | null>(null)
  const searchTimer = useRef<any>(null)

  const currentModel = models.find(m => m.name === model)
  const caps = currentModel?.capabilities ?? []
  // Ollama before 0.30 lists no capabilities at all, so keep the thinking control for those.
  const canThink = caps.length === 0 || caps.includes('thinking')
  const elsewhere = dataInfo && !dataInfo.models_on_this_computer ? dataInfo.model_host : '' // another computer
  const activeConv = activeId ? conversations.find(c => c.id === activeId) : null
  const activeProject = activeConv?.project_id ? projects.find(p => p.id === activeConv.project_id) : null

  // Theme
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    localStorage.setItem('asthra-theme', theme)
  }, [theme])

  // Toast auto-clear
  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(null), /error/i.test(toast) ? 8000 : 2600)
    return () => clearTimeout(t)
  }, [toast])

  // Follow new text only while the reader is already at the bottom.
  useEffect(() => {
    const el = wrapRef.current
    if (el && stickToBottom.current) el.scrollTo({ top: el.scrollHeight, behavior: 'instant' })
  }, [messages, streaming, progress])

  /** `moved`: the models come from another server, so the selected one may not be there. */
  async function loadModels(moved = false) {
    void api.dataInfo().then(setDataInfo).catch(() => {})
    // An Ollama with known flaws is pointed out; it does not stop the chat.
    void api.health().then(({ ollama }) => setOllamaWarning(ollama?.outdated
      ? `Ollama ${ollama.version} has known security flaws. Update it to ${ollama.minimum} or newer.`
      : null)).catch(() => {})
    try {
      const ms = await api.models()
      setModels(ms)
      setModelsError(null)
      setModel(prev => (prev && (!moved || ms.some(m => m.name === prev)) ? prev : ms[0]?.name || ''))
    } catch (e: any) {
      if (moved) setModels([]) // the old server's
      setModelsError(e.message)
    }
  }

  // Initial load. Saved chats must appear even when the model runtime is down,
  // so models are loaded separately and last.
  useEffect(() => {
    (async () => {
      try {
        const convs = await api.conversations()
        setConversations(convs)
        try { setProjects(await api.projects()) } catch { setProjects([]) } // optional (older backend)
        try { setSkills(await api.skills()) } catch { /* skills are optional */ }
        const first = convs[0]
        if (first) {
          setActiveId(first.id)
          setMessages(first.messages ?? (await api.conversation(first.id)).messages ?? [])
          setSettings(first.settings ?? {})
          setModel(first.model)
          setPinned(first.skills ?? [])
          loadedConv.current = first.id
        }
      } catch (e: any) {
        setToast(`Backend error: ${e.message}`)
      } finally {
        setLoading(false)
      }
      await loadModels()
    })()
  }, [])

  const refreshConversations = useCallback(async () => {
    setConversations(await api.conversations())
  }, [])

  const refreshProjects = useCallback(async () => {
    setProjects(await api.projects())
  }, [])

  async function selectConversation(id: string) {
    if (isNarrow()) setSidebarCollapsed(true)
    if (streaming) stopStreaming()
    setActiveId(id)
    setStats(null)
    stickToBottom.current = true
    if (loadedConv.current === id) return
    setArtifact(null)
    const conv = await api.conversation(id)
    setMessages(conv.messages ?? [])
    setSettings(conv.settings ?? {})
    setModel(conv.model)
    setPinned(conv.skills ?? [])
    loadedConv.current = id
  }

  async function newChat(projectId: string | null = null) {
    if (streaming) stopStreaming()
    setActiveId(null)
    setMessages([])
    setSettings({})
    setPinned([])
    setStats(null)
    setArtifact(null)
    loadedConv.current = null
    setNewChatProjectId(projectId)
    if (isNarrow()) setSidebarCollapsed(true)
  }

  useEffect(() => {
    function onEscape(e: KeyboardEvent) {
      if (e.key === 'Escape' && isNarrow()) setSidebarCollapsed(true)
    }
    window.addEventListener('keydown', onEscape)
    return () => window.removeEventListener('keydown', onEscape)
  }, [])

  // Global new-chat shortcuts: Ctrl/Cmd+K (always) or plain "n" when not typing.
  const newChatRef = useRef<typeof newChat>(newChat)
  newChatRef.current = newChat
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const isCmdK = (e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k'
      const isN = e.key.toLowerCase() === 'n'
        && !e.metaKey && !e.ctrlKey && !e.altKey && !e.shiftKey
      if (!isCmdK && !isN) return
      if (isN) {
        const t = e.target as HTMLElement | null
        if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable)) return
      }
      e.preventDefault()
      newChatRef.current()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  async function deleteConversation(id: string) {
    try {
      await api.deleteConversation(id)
      if (activeId === id) {
        setActiveId(null)
        setMessages([])
        setArtifact(null)
        loadedConv.current = null
      }
      await refreshConversations()
    } catch (e: any) {
      setToast(e.message)
    }
  }

  async function renameConversation(id: string, title: string) {
    try {
      await api.updateConversation(id, { title })
      await refreshConversations()
    } catch (e: any) {
      setToast(`Error: ${e.message}`)
    }
  }

  // Move an existing chat into a project, or back to General (project_id=null).
  async function moveConversation(convId: string, projectId: string | null) {
    try {
      await api.updateConversation(convId, { project_id: projectId })
      await refreshConversations()
    } catch (e: any) {
      setToast(e.message)
    }
  }

  function setModelForAll(name: string) {
    setModel(name)
    // persist to active conversation if any
    if (activeId) {
      api.updateConversation(activeId, { model: name }).then(() => refreshConversations()).catch(() => {})
    }
  }

  function saveSettings(s: Settings) {
    setSettings(s)
    if (activeId) {
      api.updateConversation(activeId, { settings: s }).then(() => refreshConversations()).catch(() => {})
    }
  }

  function openArtifact(msg: { id: string; content: string }) {
    const a = extractArtifact(msg.content)
    if (a) setArtifact({ msgId: msg.id, a })
  }

  function openSettings(tab: SettingsTab) {
    setSettingsTab(tab)
    setShowSettings(true)
  }

  function openProjects(initialId: string | null = null) {
    setProjectsInitialId(initialId)
    setShowProjects(true)
  }

  async function refreshSkills() {
    try {
      const list = await api.skills()
      setSkills(list)
      const names = new Set(list.map(s => s.name))
      setPinned(prev => prev.filter(n => names.has(n)))
      if (activeId) {
        const kept = pinned.filter(n => names.has(n))
        if (kept.length !== pinned.length) {
          api.updateConversation(activeId, { skills: kept }).then(() => refreshConversations()).catch(() => {})
        }
      }
    } catch (e: any) {
      setToast(e.message)
    }
  }

  async function toggleSkill(name: string, on: boolean) {
    const next = on ? Array.from(new Set([...pinned, name])) : pinned.filter(n => n !== name)
    setPinned(next)
    if (activeId) {
      try {
        await api.updateConversation(activeId, { skills: next })
        await refreshConversations()
      } catch (e: any) {
        setToast(e.message)
      }
    }
  }

  function stopStreaming() {
    abortRef.current?.abort()
  }

  function doSearch(q: string) {
    setSearchQuery(q)
    if (searchTimer.current) clearTimeout(searchTimer.current)
    if (!q.trim()) {
      setSearchResults([])
      return
    }
    searchTimer.current = setTimeout(async () => {
      try {
        setSearchResults(await api.search(q))
      } catch (e: any) {
        setToast(e.message)
      }
    }, 200)
  }

  function pickResult(r: SearchResult) {
    setSearchQuery('')
    setSearchResults([])
    selectConversation(r.conversation_id)
  }

  function stopEditing(chat: string) {
    setEditing(({ [chat]: _, ...others }) => others)
  }

  async function editMessage(msg: Message) {
    const chat = msg.conversation_id
    try {
      const files = await Promise.all(attachmentsOf(msg).map(a => api.withImageData(a)))
      if (loadedConv.current !== chat) return // another chat was opened while images loaded
      setEditRequest({ chat, text: msg.content, files: files.map(f => ({ ...f, uploading: false })) })
      setEditing(e => ({ ...e, [chat]: msg.id }))
    } catch (e: any) {
      setToast(`Error: ${e.message}`)
    }
  }

  // A stopped or failed reply is not reloaded, so its question still has a temporary ID.
  // Take the saved one: a message cannot be edited without it.
  async function adoptSavedIds(chat: string) {
    const saved = ((await api.conversation(chat)).messages ?? []).filter(m => m.role === 'user')
    setMessages(prev => {
      // Not all of them were saved, or another chat is on screen: leave things as they are.
      if (prev[0]?.conversation_id !== chat || prev.filter(m => m.role === 'user').length !== saved.length) return prev
      let n = 0
      return prev.map(m => {
        const match = m.role === 'user' ? saved[n++] : undefined
        return match ? { ...m, id: match.id } : m
      })
    })
  }

  // With `regenerate`, resend the history as it is and replace the last reply.
  async function handleSend(text: string, files: PendingFile[], regenerate = false) {
    const textToSend = text.trim()
    if (!regenerate && !textToSend && files.length === 0) return

    if (!model || modelsError) {
      setToast('Error: no model is available. Check that Ollama is running.')
      return false
    }

    let convId = activeId
    let conv = convId
      ? conversations.find(c => c.id === convId)
      : null

    // Create conversation if needed (optionally inside a project)
    if (!conv) {
      try {
        conv = await api.createConversation('New chat', model, settings, pinned, newChatProjectId)
      } catch (e: any) {
        setToast(`Error: ${e.message}`)
        return false // nothing was sent: the composer puts the text back
      }
      convId = conv.id
      setNewChatProjectId(null)
      setActiveId(conv.id)
      loadedConv.current = conv.id
      await refreshConversations()
    }

    // Replacing the last question: it and its reply go only now that it is sent again.
    const replacing = !regenerate && convId ? editing[convId] : undefined
    let kept = messages
    if (replacing) {
      try {
        await api.deleteMessagesFrom(convId!, replacing)
      } catch (e: any) {
        setToast(`Error: ${e.message}`)
        return false // nothing was changed: the composer puts the text back
      }
      stopEditing(convId!)
      setArtifact(null)
      const at = messages.findIndex(m => m.id === replacing)
      if (at >= 0) kept = messages.slice(0, at)
    }

    // Local optimistic user message
    const userMsg: Message = {
      id: 'tmp-' + Date.now(),
      conversation_id: convId!,
      role: 'user',
      content: textToSend,
      attachments: files.map(f => ({
        id: f.id, name: f.name, kind: f.kind, mime: f.mime, size: f.size,
        url: f.url, data_url: f.data_url, b64: f.b64,
      })),
      images: files.filter(f => f.kind === 'image').map(f => f.name),
      created_at: new Date().toISOString(),
    }
    const history = regenerate
      ? messages.filter((m, i) => !(i === messages.length - 1 && m.role === 'assistant'))
      : [...kept, userMsg]
    stickToBottom.current = true // sending a message jumps to the bottom
    setMessages(history)
    setStats(null)
    setProgress('')
    setWarnings(null)
    setStreaming(true)

    let acc = ''
    let accThink = ''
    let accTools: ToolCall[] = []
    let failed = false
    let reloaded = false

    const upsertAssistant = (patch: Partial<Message>) => {
      setMessages(prev => {
        const last = prev[prev.length - 1]
        if (last && last.id === 'streaming') {
          return [...prev.slice(0, -1), { ...last, ...patch }]
        }
        return [...prev, {
          id: 'streaming', conversation_id: convId!, role: 'assistant',
          content: '', images: [], created_at: new Date().toISOString(), ...patch,
        }]
      })
    }

    // A retry that fails must not cost the reader the answer they already had. It is
    // still saved, so put it back, unless another chat is on screen by now.
    const keepOldReply = () =>
      setMessages(prev => (prev[0]?.conversation_id === convId ? messages : prev))

    const controller = new AbortController()
    abortRef.current = controller

    try {
      const apiMessages = history
        .filter(m => m.role !== 'system')
        .map(m => ({
          role: m.role,
          content: m.content,
          attachments: m.attachments && m.attachments.length ? m.attachments : undefined,
        }))

      const finalStats = await api.chat(
        {
          model,
          messages: apiMessages,
          system: settings.system,
          temperature: settings.temperature ?? 0.7,
          max_tokens: settings.max_tokens,
          think: canThink && (settings.think ?? false),
          tools: caps.includes('tools'),
          conversation_id: convId!,
          regenerate,
        },
        chunk => {
          if (chunk.progress) {
            setProgress(chunk.progress)
            return
          }
          if (chunk.warning) {
            const item = chunk.warning
            setWarnings(w => ({ chat: convId!, items: [...(w?.chat === convId ? w.items : []), item] }))
            return
          }
          if (chunk.error) {
            failed = true
            setToast(`Error: ${chunk.error}`)
            return
          }
          if (chunk.stats) {
            setStats(chunk.stats)
            return
          }
          if (chunk.tool) {
            accTools.push(chunk.tool)
            upsertAssistant({ content: acc, thinking: accThink || undefined, tools: [...accTools] })
            return
          }
          if (chunk.thinking) accThink += chunk.thinking
          if (chunk.content) acc += chunk.content
          if (chunk.thinking || chunk.content) {
            upsertAssistant({
              content: acc, thinking: accThink || undefined,
              tools: accTools.length ? [...accTools] : undefined,
            })
          }
        },
        controller.signal,
      )

      // Persist assistant turn server-side
      if (regenerate && (failed || !(acc || accThink || accTools.length))) {
        keepOldReply()
      } else if (acc || accThink || accTools.length) {
        // A failed reply is saved too, but marked so it is not mistaken for a complete one.
        const saved = failed ? `${acc}\n\n*(Reply interrupted.)*`.trim() : acc
        await api.persistAssistant(convId!, saved, accThink || null, accTools.length ? accTools : null, regenerate)
        const fresh = await api.conversation(convId!)
        setMessages(fresh.messages ?? [])
        reloaded = true
      }
      void finalStats
      await refreshConversations()
    } catch (e: any) {
      if (e.name !== 'AbortError') setToast(`Error: ${e.message}`)
      if (e.name === 'AbortError' && acc) {
        // The user pressed Stop: keep what they already saw.
        api.persistAssistant(convId!, `${acc}\n\n*(Stopped.)*`, accThink || null,
          accTools.length ? accTools : null, regenerate)
          .then(() => refreshConversations())
          .catch(err => setToast(`Error: ${err.message}`))
      } else if (regenerate) {
        keepOldReply() // nothing was saved, so the old answer stands
      }
    } finally {
      if (!reloaded) adoptSavedIds(convId!).catch(() => {}) // the next reload gets them too
      setProgress('')
      setStreaming(false)
      abortRef.current = null
      // Replace the temporary streaming id with the persisted one (already reloaded above)
      setMessages(prev => prev.map(m => (m.id === 'streaming' ? { ...m, id: 'assistant-' + Date.now() } : m)))
    }
  }

  async function handleUpload(file: File): Promise<PendingFile> {
    const up = await api.upload(file)
    return { ...up, uploading: false }
  }

  async function regenerate() {
    if (!activeId || messages.length === 0) return
    if (!messages.some(m => m.role === 'user')) return
    await handleSend('', [], true)
  }

  if (loading) {
    return (
      <div className="empty" style={{ paddingTop: 0 }}>
        <span className="spinner" style={{ width: 26, height: 26, borderWidth: 3 }} />
        <p style={{ marginTop: 16 }}>Loading…</p>
      </div>
    )
  }

  // Shown above the reply they are about, or after the question while there is none.
  const warningsAt = messages[messages.length - 1]?.role === 'assistant' ? messages.length - 1 : messages.length
  const lastQuestionAt = messages.map(m => m.role).lastIndexOf('user')
  const warningsBox = warnings && warnings.chat === activeId
    ? <ReplyWarnings items={warnings.items} onDismiss={() => setWarnings(null)} />
    : null

  return (
    <div className="app">
      <Sidebar
        collapsed={sidebarCollapsed}
        conversations={conversations}
        activeId={activeId}
        theme={theme}
        projects={projects}
        onNew={newChat}
        onSelect={selectConversation}
        onDelete={deleteConversation}
        onRename={renameConversation}
        onMoveProject={moveConversation}
        onTheme={() => setTheme(t => (t === 'light' ? 'dark' : 'light'))}
        onOpenSettings={() => openSettings('prefs')}
        onNewProject={() => openProjects(null)}
        onOpenProject={id => openProjects(id)}
        onNewInProject={id => newChat(id)}
        searchQuery={searchQuery}
        searchResults={searchResults}
        onSearch={doSearch}
        onPickResult={pickResult}
      />

      {!sidebarCollapsed && (
        <div className="sidebar-backdrop" onClick={() => setSidebarCollapsed(true)} />
      )}

      <div className="main">
        <div className="topbar">
          <button className="hamburger" onClick={() => setSidebarCollapsed(c => !c)} title="Toggle sidebar" aria-label="Toggle sidebar">
            ☰
          </button>
          {activeProject && (
            <button className="proj-chip" title={`Project: ${activeProject.name}`} onClick={() => openProjects(activeProject.id)}>
              ▣ {activeProject.name}
            </button>
          )}
          <div className="conv-title">{activeConv?.title || 'New chat'}</div>
          <div className="topbar-right">
            {activeId && (
              <ExportMenu
                convId={activeId}
                title={conversations.find(c => c.id === activeId)?.title || 'Conversation'}
              />
            )}
            <div className="model-pick">
              <div className="model-select-wrap">
                <span className={`dot ${modelsError || !model ? 'off' : ''}`} />
                <select
                  aria-label="Model"
                  className="model-select"
                  value={model}
                  onChange={e => setModelForAll(e.target.value)}
                >
                  {/* A chat's model may no longer be installed; still show which one it is. */}
                  {!currentModel && <option value={model}>{model || 'no model'}</option>}
                  {models.map(m => (
                    <option key={m.name} value={m.name}>
                      {m.name}
                      {m.parameter_size ? ` · ${m.parameter_size}` : ''}
                    </option>
                  ))}
                </select>
                <span className="chev">▾</span>
              </div>
              {elsewhere && <div className="model-host" title={`Models on ${elsewhere}`}>Models on {elsewhere}</div>}
              {!elsewhere && currentModel?.changed && (
                <div className="model-host" title={`${model} was changed by its publisher since Asthra listed it, so it may behave differently.`}>
                  Changed since listed
                </div>
              )}
            </div>
          </div>
        </div>

        <div className="panes">
        <div className="chat-col">
        {modelsError && (
          <div className="runtime-banner" role="alert">
            <span>Can't reach Ollama{elsewhere && ` on ${elsewhere}`}, so messages can't be sent. Your chats are safe.</span>
            {elsewhere && <button className="btn btn-ghost" onClick={() => openSettings('server')}>Model server…</button>}
            <button className="btn btn-ghost" onClick={() => loadModels()}>Retry</button>
          </div>
        )}
        {ollamaWarning && (
          <div className="runtime-banner caution" role="status">
            <span>{ollamaWarning}</span>
            <button className="btn btn-ghost" onClick={() => setOllamaWarning(null)}>Dismiss</button>
          </div>
        )}
        <div
          className="messages-wrap"
          ref={wrapRef}
          onScroll={e => {
            const el = e.currentTarget
            stickToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80
          }}
        >
          {messages.length === 0 ? (
            <div className="empty">
              <div className="big-logo">A</div>
              <h1>How can I help today?</h1>
              <p>
                {dataInfo?.models_on_this_computer && !dataInfo.cloud_models
                  ? `Chat locally with ${model || 'your models'} — fast, private, no cloud.`
                  : `Chat with ${model || 'your models'}.`}
              </p>
              <div className="suggestions">
                {SUGGESTIONS.map((s, i) => (
                  <button key={i} className="suggestion" onClick={() => handleSend(s.text, [])}>
                    <span className="s-icon">{s.icon}</span>
                    {s.text}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="messages">
              {messages.map((m, i) => (
                <Fragment key={m.id}>
                {i === warningsAt && warningsBox}
                <MessageView
                  msg={m}
                  streaming={streaming && i === messages.length - 1 && m.role === 'assistant'}
                  stats={i === messages.length - 1 && m.role === 'assistant' ? stats : null}
                  isLast={i === messages.length - 1}
                  onRegenerate={i === messages.length - 1 && m.role === 'assistant' && !streaming ? regenerate : undefined}
                  hasArtifact={m.role === 'assistant' && !streaming ? !!extractArtifact(m.content) : false}
                  onOpenArtifact={m.role === 'assistant' ? () => openArtifact(m) : undefined}
                  onEdit={i === lastQuestionAt && !streaming && !m.id.startsWith('tmp-') ? () => editMessage(m) : undefined}
                />
                </Fragment>
              ))}
              {warningsAt === messages.length && warningsBox}
              {/* Where the reply will appear. Present but empty at first, so the text is announced. */}
              {streaming && messages[messages.length - 1]?.id !== 'streaming' && (
                <div className="msg assistant">
                  <div className="avatar">A</div>
                  <div className="body">
                    <div className="role-label">Asthra</div>
                    <div className="progress-line" role="status">{progress}</div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="composer-wrap">
          <div className="composer-outer">
            <Composer
              draftKey={activeId ?? `new:${newChatProjectId ?? ''}`}
              disabled={false}
              streaming={streaming}
              think={settings.think ?? false}
              canThink={canThink}
              onThink={v => setSettings(s => ({ ...s, think: v }))}
              onSend={handleSend}
              onStop={stopStreaming}
              editRequest={editRequest}
              editing={!!activeId && !!editing[activeId]}
              onCancelEdit={() => activeId && stopEditing(activeId)}
              onUpload={handleUpload}
              onError={m => setToast(m)}
              skills={skills}
              pinned={pinned}
              onToggleSkill={toggleSkill}
              onAddSkill={() => openSettings('skills')}
            />
            <p className="disclaimer">Answers are generated by a model and can be wrong. Check important facts.</p>
          </div>
        </div>
        </div>

          {artifact && (
            <ArtifactPane artifact={artifact.a} onClose={() => setArtifact(null)} />
          )}
        </div>
      </div>

      {showSettings && (
        <SettingsModal
          initial={settings}
          modelCapabilities={caps}
          onSave={saveSettings}
          onClose={() => setShowSettings(false)}
          initialTab={settingsTab}
          skills={skills}
          onSkillsChanged={refreshSkills}
          onServerChanged={() => loadModels(true)}
          onError={m => setToast(m)}
        />
      )}

      {showProjects && (
        <ProjectsManager
          projects={projects}
          initialId={projectsInitialId}
          skills={skills}
          onChanged={() => { refreshProjects(); refreshConversations() }}
          onNewInProject={id => { setShowProjects(false); newChat(id) }}
          onClose={() => setShowProjects(false)}
          onError={m => setToast(m)}
        />
      )}

      {toast && <div className="toast">{toast}</div>}
    </div>
  )
}
