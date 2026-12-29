import { useState, type ReactNode } from 'react'
import { type Conversation, type SearchResult, type Project } from '../../api'
import { Icon, Logo } from '../../Icon'
import { DeleteItem, ItemMenu } from './ItemMenu'

interface Props {
  collapsed: boolean
  conversations: Conversation[]
  activeId: string | null
  theme: 'light' | 'dark'
  projects: Project[]
  onNew: (projectId?: string | null) => void
  onSelect: (id: string) => void
  onDelete: (id: string) => void
  onRename: (id: string, title: string) => void
  onMoveProject: (convId: string, projectId: string | null) => void
  onTheme: () => void
  onOpenSettings: () => void
  onNewProject: () => void
  onOpenProject: (id: string) => void
  onNewInProject: (id: string) => void
  searchQuery: string
  searchResults: SearchResult[]
  onSearch: (q: string) => void
  onPickResult: (r: SearchResult) => void
  instead?: ReactNode // of the chats, while another workspace is open
}

/** What can be done with a chat: rename it, move it to a project or General, or delete it. */
function ConvMenu({
  conv,
  projects,
  onMove,
  onDelete,
  onRename,
  close,
}: {
  conv: Conversation
  projects: Project[]
  onMove: (projectId: string | null) => void
  onDelete: () => void
  onRename: (title: string) => void
  close: () => void
}) {
  const [draftTitle, setDraftTitle] = useState<string | null>(null) // null = not renaming
  return (
    <>
      {draftTitle === null ? (
        <button className="convmenu-item" onClick={() => setDraftTitle(conv.title)}>
          <Icon name="edit" size={16} />
          <span className="convmenu-name">Rename</span>
        </button>
      ) : (
        <form
          className="convmenu-confirm"
          onSubmit={e => {
            e.preventDefault()
            const title = draftTitle.trim()
            if (title) onRename(title)
            close()
          }}
        >
          <input autoFocus aria-label="Chat Name" maxLength={100} value={draftTitle}
            onChange={e => setDraftTitle(e.target.value)} />
          <button className="btn btn-primary" type="submit">Save</button>
        </form>
      )}
      <div className="convmenu-sep" />
      <div className="convmenu-label">Move To</div>
      {projects.map(pr => (
        <button
          key={pr.id}
          className={`convmenu-item ${conv.project_id === pr.id ? 'current' : ''}`}
          onClick={() => { onMove(pr.id); close() }}
        >
          <Icon name="folder" size={16} />
          <span className="convmenu-name">{pr.name}</span>
          {conv.project_id === pr.id && <Icon name="check" size={16} />}
        </button>
      ))}
      <button
        className={`convmenu-item ${conv.project_id == null ? 'current' : ''}`}
        onClick={() => { onMove(null); close() }}
      >
        <Icon name="chat" size={16} />
        <span className="convmenu-name">General</span>
        {conv.project_id == null && <Icon name="check" size={16} />}
      </button>
      <div className="convmenu-sep" />
      <DeleteItem label="Delete Chat" onDelete={() => { onDelete(); close() }} />
    </>
  )
}

export function Sidebar(p: Props) {
  const [open, setOpen] = useState<Record<string, boolean>>({})
  const isOpen = (id: string) => open[id] ?? true
  const general = p.conversations.filter(c => !c.project_id)
  const projectGroups = p.projects.map(pr => ({
    pr,
    convs: p.conversations.filter(c => c.project_id === pr.id),
  }))
  const menuOf = (c: Conversation, close: () => void) => (
    <ConvMenu
      conv={c}
      projects={p.projects}
      onMove={pid => p.onMoveProject(c.id, pid)}
      onDelete={() => p.onDelete(c.id)}
      onRename={title => p.onRename(c.id, title)}
      close={close}
    />
  )

  return (
    <aside className={`sidebar ${p.collapsed ? 'collapsed' : ''}`}>
      <div className="sidebar-header">
        <div className="brand">
          <Logo />
          Asthra
        </div>
      </div>

      {!p.instead && (
      <button className="new-chat-btn" title="New Chat (Ctrl/⌘+K)" onClick={() => p.onNew()}>
        <Icon name="plus" /> New Chat
      </button>
      )}

      {!p.instead && (
      <div className="search-wrap">
        <Icon name="search" size={16} />
        <input
          aria-label="Search Chats"
          className="search-input"
          placeholder="Search Chats…"
          value={p.searchQuery}
          onChange={e => p.onSearch(e.target.value)}
        />
        {p.searchQuery && (
          <button className="search-clear" title="Clear Search" aria-label="Clear Search" onClick={() => p.onSearch('')}><Icon name="close" size={14} /></button>
        )}
      </div>
      )}

      {p.instead ?? (p.searchQuery ? (
        <div className="conv-list search-results">
          <div className="conv-group-label">Results</div>
          {p.searchResults.length === 0 ? (
            <div className="conv-empty">No matches</div>
          ) : (
            p.searchResults.map(r => (
              <button
                key={r.message_id}
                className="search-result"
                onClick={() => p.onPickResult(r)}
                title={r.conversation_title}
              >
                <div className="sr-title">
                  <span className="sr-name">{r.conversation_title}</span>
                  <span className="sr-role">{r.role === 'user' ? 'You' : 'Asthra'}</span>
                </div>
                <div className="sr-snippet">{r.snippet}</div>
              </button>
            ))
          )}
        </div>
      ) : (
        <div className="conv-list">
          <div className="proj-section">
            <div className="conv-group-label proj-head">
              <span>Projects</span>
              <button className="proj-add" title="New Project" aria-label="New Project" onClick={p.onNewProject}><Icon name="plus" size={16} /></button>
            </div>
            {projectGroups.length === 0 && (
              <div className="proj-none">None yet. A project groups related chats.</div>
            )}
            {projectGroups.map(({ pr, convs }) => (
              <div key={pr.id} className="proj-group">
                <div
                  className="proj-row"
                  onClick={() => p.onOpenProject(pr.id)}
                  title="Manage This Project"
                >
                  <button
                    className="proj-caret"
                    title={isOpen(pr.id) ? 'Collapse' : 'Expand'}
                    aria-label={isOpen(pr.id) ? 'Collapse' : 'Expand'}
                    onClick={e => { e.stopPropagation(); setOpen(o => ({ ...o, [pr.id]: !isOpen(pr.id) })) }}
                  >
                    <Icon name={isOpen(pr.id) ? 'down' : 'right'} size={16} />
                  </button>
                  <button className="proj-name"><Icon name="folder" size={16} /><span>{pr.name}</span></button>
                  <span className="proj-count">{convs.length}</span>
                  <button
                    className="proj-new"
                    title="New Chat in This Project"
                    aria-label="New Chat in This Project"
                    onClick={e => { e.stopPropagation(); p.onNewInProject(pr.id) }}
                  >
                    <Icon name="plus" size={16} />
                  </button>
                </div>
                {isOpen(pr.id) && convs.length === 0 && (
                  <div className="conv-empty proj-sub-empty">No chats yet</div>
                )}
                {isOpen(pr.id) && convs.map(c => (
                  <div
                    key={c.id}
                    className={`conv-item proj-conv ${c.id === p.activeId ? 'active' : ''}`}
                    onClick={() => p.onSelect(c.id)}
                    title={c.title}
                  >
                    <button className="title" aria-current={c.id === p.activeId ? 'page' : undefined}>{c.title}</button>
                    <ItemMenu>{close => menuOf(c, close)}</ItemMenu>
                  </div>
                ))}
              </div>
            ))}
          </div>

          <div className="conv-group-label">General</div>
          {general.length === 0 && (
            <div className="conv-empty">No general chats yet</div>
          )}
          {general.map(c => (
            <div
              key={c.id}
              className={`conv-item ${c.id === p.activeId ? 'active' : ''}`}
              onClick={() => p.onSelect(c.id)}
              title={c.title}
            >
              <button className="title" aria-current={c.id === p.activeId ? 'page' : undefined}>{c.title}</button>
              <ItemMenu>{close => menuOf(c, close)}</ItemMenu>
            </div>
          ))}
        </div>
      ))}

      <div className="sidebar-footer">
        <div className="foot-actions">
          <button className="foot-btn" onClick={p.onOpenSettings}>
            <Icon name="settings" size={16} />Settings
          </button>
          <button className="foot-btn" onClick={p.onTheme} title="Toggle Theme">
            <Icon name={p.theme === 'light' ? 'moon' : 'sun'} size={16} />{p.theme === 'light' ? 'Dark' : 'Light'}
          </button>
        </div>
      </div>
    </aside>
  )
}
