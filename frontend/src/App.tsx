import { Fragment, useEffect, useRef, useState } from 'react'
import { api, type Message, type Model, type Settings, type Skill, type SearchResult } from './api'
import { Sidebar } from './features/chat/Sidebar'
import { Message as MessageView } from './features/chat/Message'
import { Composer, type PendingFile } from './features/chat/Composer'
import { SettingsModal, type Tab as SettingsTab } from './features/settings/Settings'
import { ProjectsManager } from './features/projects/ProjectsManager'
import { ArtifactPane } from './features/chat/ArtifactPane'
import { ChatSettings } from './features/chat/ChatSettings'
import { ModelMenu } from './features/chat/ModelMenu'
import { Playground } from './features/playground/Playground'
import { RunsDrawer } from './features/playground/RunsDrawer'
import { TestList } from './features/playground/TestList'
import { taskOf, type TaskId } from './features/playground/tasks'
import { useRuns } from './features/playground/useRuns'
import { WorkspaceSwitch } from './features/workspaces/WorkspaceSwitch'
import { extractArtifact, type Artifact } from './features/chat/artifact'
import { useChatStream } from './features/chat/useChatStream'
import { useConversations } from './features/chat/useConversations'
import { useModels } from './features/settings/useModels'
import { usable, usableForSpeech, whyNotReady } from './features/models/models'
import { useDownloads } from './features/models/useDownloads'
import { Icon, Logo, type IconName } from './Icon'
import { useTheme } from './useTheme'
import { useToast } from './useToast'
import { readsPages } from './util'
import type { WorkspaceId } from './workspaces'

const SUGGESTIONS: { icon: IconName; text: string }[] = [
  { icon: 'bulb', text: 'Explain a concept in simple terms' },
  { icon: 'artifact', text: 'Build me a small interactive HTML page or chart' },
  { icon: 'code', text: 'Help me write and debug some code' },
  { icon: 'text', text: 'Summarize or rewrite a piece of text' },
]

/** What the model did not get to read. Stays until dismissed or the next message. */
function ReplyWarnings({ items, onDismiss }: { items: string[]; onDismiss: () => void }) {
  return (
    <div className="reply-warnings" role="alert">
      <Icon name="alert" />
      <ul>{items.map(item => <li key={item}>{item}</li>)}</ul>
      <button onClick={onDismiss} title="Dismiss" aria-label="Dismiss Warnings"><Icon name="close" size={16} /></button>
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
      <button className="icon-btn" onClick={() => setOpen(o => !o)} title="Export Conversation" aria-label="Export Conversation">
        <Icon name="download" />
      </button>
      {open && (
        <>
          <div className="popover-backdrop" onClick={() => setOpen(false)} />
          <div className="export-menu">
            <div className="export-menu-label">{title}</div>
            <button onClick={() => go('md')}><Icon name="download" size={16} />Markdown (.md)</button>
            <button onClick={() => go('html')}><Icon name="download" size={16} />HTML (.html)</button>
          </div>
        </>
      )}
    </div>
  )
}

/** Matches the `max-width: 720px` rule in styles.css, where the sidebar overlays the page. */
const isNarrow = () => window.innerWidth <= 720

export default function App() {
  const { toast, setToast } = useToast()
  const look = useTheme()
  const [workspace, setWorkspace] = useState<WorkspaceId>('chat')
  const [test, setTest] = useState<TaskId>('make')
  const [openTests, setOpenTests] = useState<TaskId[]>([]) // each keeps its input and its results
  const testRuns = useRuns(setToast)
  const [showRuns, setShowRuns] = useState(false)
  const {
    models, onnxModels, pictureModels, speechModels, loadKeptModels, model, setModel, currentModel, caps, canThink, modelsError, loadModels,
    ollamaWarning, dismissOllamaWarning, dataInfo, elsewhere,
  } = useModels()
  const {
    conversations, setConversations, refreshConversations, renameConversation, moveConversation,
    projects, setProjects, refreshProjects, searchQuery, searchResults, doSearch, endSearch,
  } = useConversations(setToast)
  const arriving = useDownloads(name => { setToast(`${name} is ready.`); void loadModels() })
  const [activeId, setActiveId] = useState<string | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [settings, setSettings] = useState<Settings>({})
  const [skills, setSkills] = useState<Skill[]>([])
  const [pinned, setPinned] = useState<string[]>([])
  const [settingsTab, setSettingsTab] = useState<SettingsTab>('look')
  const [artifact, setArtifact] = useState<{ msgId: string; a: Artifact } | null>(null)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(isNarrow)
  const [showSettings, setShowSettings] = useState(false)
  const [showChatSettings, setShowChatSettings] = useState(false)
  const [loading, setLoading] = useState(true)
  const [showProjects, setShowProjects] = useState(false)
  const [projectsInitialId, setProjectsInitialId] = useState<string | null>(null)
  const [newChatProjectId, setNewChatProjectId] = useState<string | null>(null)
  const wrapRef = useRef<HTMLDivElement>(null)
  const stickToBottom = useRef(true) // false while the reader is scrolled up
  const loadedConv = useRef<string | null>(null)

  const activeConv = activeId ? conversations.find(c => c.id === activeId) : null
  const activeProject = activeConv?.project_id ? projects.find(p => p.id === activeConv.project_id) : null
  const chatProject = activeId ? activeProject : projects.find(p => p.id === newChatProjectId)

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

  const {
    streaming, progress, stats, setStats, warnings, dismissWarnings,
    editing, editRequest, editMessage, stopEditing, send, regenerate, stopStreaming,
  } = useChatStream({
    messages, setMessages, loadedConv, model, settings, caps, canThink, openChat, refreshConversations, setToast,
    onSend: () => { stickToBottom.current = true }, // sending a message jumps to the bottom
    onReplace: () => setArtifact(null),
  })

  // Follow new text only while the reader is already at the bottom.
  useEffect(() => {
    const el = wrapRef.current
    if (el && stickToBottom.current) el.scrollTo({ top: el.scrollHeight, behavior: 'instant' })
  }, [messages, streaming, progress, workspace])

  async function selectConversation(id: string) {
    if (isNarrow()) setSidebarCollapsed(true)
    setWorkspace('chat')
    stopStreaming()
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
    setWorkspace('chat')
    stopStreaming()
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
      const isN = workspace === 'chat' && e.key.toLowerCase() === 'n'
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
  }, [workspace])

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

  function pickModel(picked: Model) {
    const { name } = picked
    setModel(name)
    // persist to active conversation if any
    if (activeId) {
      api.updateConversation(activeId, { model: name }).then(() => refreshConversations()).catch(() => {})
    }
  }

  function saveSettings(s: Settings) {
    setSettings(s)
    if (activeId) {
      api.updateConversation(activeId, { settings: s }).then(() => refreshConversations())
        .catch(e => setToast(`Error: ${e.message}`)) // the reply would use the old ones
    }
  }

  function openArtifact(msg: { id: string; content: string }) {
    const a = extractArtifact(msg.content)
    if (a) setArtifact({ msgId: msg.id, a })
  }

  function openWorkspace(id: WorkspaceId) {
    setWorkspace(id)
    setShowRuns(false)
    if (id !== 'playground') return
    showTest(test)
    void testRuns.refresh()
  }

  function showTest(task: TaskId) {
    setTest(task)
    setOpenTests(all => (all.includes(task) ? all : [...all, task]))
  }

  function openTest(task: TaskId, run?: string) {
    showTest(task)
    if (run) void testRuns.open(run)
    if (isNarrow()) setSidebarCollapsed(true)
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

  function pickResult(r: SearchResult) {
    endSearch()
    selectConversation(r.conversation_id)
  }

  /** The chat to send to, created if there is none yet. Null if nothing can be sent. */
  async function openChat(): Promise<string | null> {
    if (!model || modelsError) {
      setToast('Error: no model is available. Check that Ollama is running.')
      return null
    }

    let conv = activeId ? conversations.find(c => c.id === activeId) : null

    // Create conversation if needed (optionally inside a project)
    if (!conv) {
      try {
        conv = await api.createConversation('New Chat', model, settings, pinned, newChatProjectId)
      } catch (e: any) {
        setToast(`Error: ${e.message}`)
        return null
      }
      setNewChatProjectId(null)
      setActiveId(conv.id)
      loadedConv.current = conv.id
      await refreshConversations()
    }
    return conv.id
  }

  async function handleUpload(file: File): Promise<PendingFile> {
    const up = await api.upload(file)
    return { ...up, uploading: false }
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
    ? <ReplyWarnings items={warnings.items} onDismiss={dismissWarnings} />
    : null

  return (
    <div className="app">
      <Sidebar
        collapsed={sidebarCollapsed}
        conversations={conversations}
        activeId={activeId}
        theme={look.theme}
        projects={projects}
        onNew={newChat}
        onSelect={selectConversation}
        onDelete={deleteConversation}
        onRename={renameConversation}
        onMoveProject={moveConversation}
        onTheme={look.toggleTheme}
        onOpenSettings={() => openSettings('look')}
        onNewProject={() => openProjects(null)}
        onOpenProject={id => openProjects(id)}
        onNewInProject={id => newChat(id)}
        searchQuery={searchQuery}
        searchResults={searchResults}
        onSearch={doSearch}
        onPickResult={pickResult}
        instead={workspace === 'playground' ? (
          <TestList task={test} onOpen={task => openTest(task)} />
        ) : undefined}
      />

      {!sidebarCollapsed && (
        <div className="sidebar-backdrop" onClick={() => setSidebarCollapsed(true)} />
      )}

      <div className="main">
        <div className="topbar">
          <button className="icon-btn" onClick={() => setSidebarCollapsed(c => !c)} title="Toggle Sidebar" aria-label="Toggle Sidebar">
            <Icon name="menu" />
          </button>
          {workspace === 'chat' && activeProject && (
            <button className="proj-chip" title={`Project: ${activeProject.name}`} onClick={() => openProjects(activeProject.id)}>
              <Icon name="folder" size={16} /><span>{activeProject.name}</span>
            </button>
          )}
          {workspace === 'chat'
            ? <div className="conv-title">{activeConv?.title || 'New Chat'}</div>
            : <h1 className="conv-title">{taskOf(test).name}</h1>}
          <WorkspaceSwitch current={workspace} onSwitch={openWorkspace} />
          {workspace === 'playground' && (
            <button className="icon-btn" title="Earlier Runs" aria-label="Earlier Runs" aria-haspopup="dialog" onClick={() => setShowRuns(true)}>
              <Icon name="history" size={20} />
            </button>
          )}
          {workspace === 'chat' && <div className="topbar-right">
            {activeId && (
              <ExportMenu
                convId={activeId}
                title={conversations.find(c => c.id === activeId)?.title || 'Conversation'}
              />
            )}
            <button className="icon-btn" onClick={() => setShowChatSettings(true)} title="Settings for This Chat" aria-label="Settings for This Chat">
              <Icon name="tune" />
            </button>
            <div className="model-pick">
              <ModelMenu models={models} model={model} reachable={!modelsError} onPick={pickModel} onAdd={() => openSettings('models')} />
              {elsewhere && <div className="model-host" title={`Models on ${elsewhere}`}>Models on {elsewhere}</div>}
              {!elsewhere && currentModel?.changed && (
                <div className="model-host" title={`${model} was changed by its publisher since Asthra listed it, so it may behave differently.`}>
                  Changed since listed
                </div>
              )}
            </div>
          </div>}
        </div>

        {openTests.map(task => (
          <Playground key={task} task={task} hidden={workspace !== 'playground' || task !== test} preferred={model}
            {...(taskOf(task).draws ? { models: usable(pictureModels.models), reachable: true, elsewhere: '', obstacle: whyNotReady(pictureModels) }
              : taskOf(task).hears ? { models: usableForSpeech(speechModels), reachable: true, elsewhere: '' }
              : taskOf(task).finds ? { models: onnxModels, reachable: true, elsewhere: '' } : { models, reachable: !modelsError, elsewhere: elsewhere || '' })}
            opened={testRuns.opened?.task === task ? testRuns.opened : null} saved={testRuns.current[task] ?? null}
            onSaved={run => testRuns.show(task, run)} onError={setToast}
            onRetry={() => loadModels()} onAddModels={() => openSettings('models')} />
        ))}
        {/* Hidden, not removed: a reply goes on, and what was typed stays. */}
        <div className="panes" hidden={workspace !== 'chat'}>
        <div className="chat-col">
        {modelsError && (
          <div className="runtime-banner" role="alert">
            <span>Can't reach Ollama{elsewhere && ` on ${elsewhere}`}, so messages can't be sent. Your chats are safe.</span>
            {elsewhere && <button className="btn btn-ghost" onClick={() => openSettings('models')}>Model Server…</button>}
            <button className="btn btn-ghost" onClick={() => loadModels()}>Retry</button>
          </div>
        )}
        {currentModel && readsPages(currentModel) && (
          <div className="runtime-banner caution" role="status">
            <span>{model} only reads scanned pages. It is not made for chatting, so its answers may make no sense. Choose another model above.</span>
          </div>
        )}
        {ollamaWarning && (
          <div className="runtime-banner caution" role="status">
            <span>{ollamaWarning}</span>
            <button className="btn btn-ghost" onClick={dismissOllamaWarning}>Dismiss</button>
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
              <Logo size={52} />
              <h1>How Can I Help Today?</h1>
              <p>
                {dataInfo?.models_on_this_computer && !dataInfo.cloud_models
                  ? `Chat locally with ${model || 'your models'} — fast, private, no cloud.`
                  : `Chat with ${model || 'your models'}.`}
              </p>
              <div className="suggestions">
                {SUGGESTIONS.map((s, i) => (
                  <button key={i} className="suggestion" onClick={() => send(s.text, [])}>
                    <Icon name={s.icon} />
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
                  <div className="body">
                    <div className="sr-only">Asthra</div>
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
              onThink={think => saveSettings({ ...settings, think })}
              onSend={send}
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

      {showChatSettings && (
        <ChatSettings initial={settings} project={chatProject?.name} onSave={saveSettings} onClose={() => setShowChatSettings(false)} />
      )}

      {showRuns && workspace === 'playground' && (
        <RunsDrawer runs={testRuns.runs} current={testRuns.current[test] ?? null} onDelete={testRuns.remove} onClose={() => setShowRuns(false)}
          onStop={testRuns.stop} onEnded={testRuns.refresh}
          onOpen={run => { setShowRuns(false); openTest(run.task, run.id) }} />
      )}

      {showSettings && (
        <SettingsModal
          look={look}
          onClose={() => setShowSettings(false)}
          initialTab={settingsTab}
          skills={skills}
          onSkillsChanged={refreshSkills}
          models={models}
          onnxModels={onnxModels}
          pictureModels={pictureModels}
          speechModels={speechModels}
          onKeptModels={loadKeptModels}
          modelsReachable={!modelsError}
          elsewhere={elsewhere || ''}
          arriving={arriving}
          onModelsChanged={() => loadModels(true)}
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
