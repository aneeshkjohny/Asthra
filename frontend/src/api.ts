// Asthra API client — all calls go to the local FastAPI backend,
// which proxies to Ollama on localhost. No external services.

export interface Health {
  ollama?: { version: string | null; outdated: boolean; minimum: string }
}

/** Where everything is kept, and which settings let any of it leave this computer. */
export interface DataInfo {
  database: string
  uploads: string
  model_host: string
  models_on_this_computer: boolean
  cloud_models: boolean
  python_tool: boolean
  retention_days: number
}

export interface ModelServer {
  url: string
  default_url: string
  saved: boolean
  this_computer: boolean
}

export type ModelServerTest = { ok: true; version: string | null; models: number } | { ok: false; error: string }

export interface Model {
  name: string
  size: number
  family: string
  parameter_size: string
  quantization: string
  capabilities: string[]
  changed?: boolean // not the build that models.json describes
}

export interface Conversation {
  id: string
  title: string
  model: string
  settings: Settings
  skills?: string[]
  project_id?: string | null
  created_at: string
  updated_at: string
  messages?: Message[]
}

export interface Project {
  id: string
  name: string
  description: string
  system_prompt: string
  default_skills: string[]
  n_conversations: number
  n_files: number
  created_at: string
  updated_at: string
  files?: ProjectFile[]
}

export interface ProjectFile {
  id: string
  project_id: string
  name: string
  kind: AttachmentKind
  mime?: string
  size?: number
  created_at: string
  url?: string
}

export interface Skill {
  name: string
  description: string
  content?: string
  body?: string
}

export type AttachmentKind = 'image' | 'text' | 'code' | 'data' | 'pdf' | 'office' | 'file'

export interface Attachment {
  id?: string
  name: string
  kind: AttachmentKind
  mime?: string
  size?: number
  url?: string
  b64?: string
  data_url?: string
  text?: string
}

export interface ToolCall {
  name: string
  args?: Record<string, unknown>
  result?: string
}

export interface Message {
  id: string
  conversation_id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  thinking?: string | null
  attachments?: Attachment[]
  images: string[]
  tools?: ToolCall[]
  created_at: string
}

export interface SearchResult {
  conversation_id: string
  conversation_title: string
  message_id: string
  role: string
  snippet: string
  created_at: string
}

export interface Settings {
  system?: string
  temperature?: number
  max_tokens?: number
  think?: boolean
}

export interface ChatChunk {
  content?: string
  thinking?: string
  tool?: ToolCall
  /** What the server is doing before the reply starts. Not part of the reply. */
  progress?: string
  /** Something the model will not get to read for this reply. */
  warning?: string
  done?: boolean
  stats?: {
    duration_s: number
    eval_count: number
    eval_duration_s: number
    prompt_eval_count: number
  }
  error?: string
  code?: string
  status?: number
  finish_reason?: string
}

const BASE = '' // same-origin; vite proxies /api in dev

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const text = await res.text().catch(() => '')
    let detail: unknown
    try {
      detail = JSON.parse(text).detail
    } catch {
      // not JSON: show the body as it is
    }
    // The server's own sentence, such as why a file was refused.
    if (typeof detail === 'string') throw new Error(detail)
    throw new Error(`API ${res.status}: ${text || res.statusText}`)
  }
  return res.json()
}

/** For calls with no response body we need: fail loudly on an HTTP error. */
async function ok(res: Response): Promise<void> {
  if (!res.ok) {
    const text = await res.text().catch(() => '')
    throw new Error(`API ${res.status}: ${text || res.statusText}`)
  }
}

const sending = (method: string, body: unknown): RequestInit =>
  ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

export const api = {
  modelServer(): Promise<ModelServer> {
    return fetch(`${BASE}/api/model-server`).then(r => json<ModelServer>(r))
  },

  setModelServer(url: string): Promise<ModelServer> {
    return fetch(`${BASE}/api/model-server`, sending('PUT', { url })).then(r => json<ModelServer>(r))
  },

  forgetModelServer(): Promise<ModelServer> {
    return fetch(`${BASE}/api/model-server`, { method: 'DELETE' }).then(r => json<ModelServer>(r))
  },

  testModelServer(url: string): Promise<ModelServerTest> {
    return fetch(`${BASE}/api/model-server/test`, sending('POST', { url })).then(r => json<ModelServerTest>(r))
  },

  dataInfo(): Promise<DataInfo> {
    return fetch(`${BASE}/api/data`).then(r => json<DataInfo>(r))
  },

  exportAllUrl: `${BASE}/api/export`,

  deleteEverything(): Promise<void> {
    return fetch(`${BASE}/api/data`, {
      method: 'DELETE',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confirm: 'DELETE' }),
    }).then(ok)
  },

  health(): Promise<Health> {
    return fetch(`${BASE}/api/health`).then(r => json<Health>(r))
  },

  models(): Promise<Model[]> {
    return fetch(`${BASE}/api/models`).then(r => json<Model[]>(r))
  },

  conversations(): Promise<Conversation[]> {
    return fetch(`${BASE}/api/conversations`).then(r => json<Conversation[]>(r))
  },

  conversation(id: string): Promise<Conversation> {
    return fetch(`${BASE}/api/conversations/${id}`).then(r => json<Conversation>(r))
  },

  createConversation(title: string, model: string, settings: Settings, skills: string[] = [], projectId?: string | null): Promise<Conversation> {
    return fetch(`${BASE}/api/conversations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title, model, settings, skills, project_id: projectId || null }),
    }).then(r => json<Conversation>(r))
  },

  updateConversation(id: string, patch: Partial<Pick<Conversation, 'title' | 'model' | 'settings' | 'skills' | 'project_id'>>): Promise<Conversation> {
    return fetch(`${BASE}/api/conversations/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    }).then(r => json<Conversation>(r))
  },

  deleteConversation(id: string): Promise<void> {
    return fetch(`${BASE}/api/conversations/${id}`, { method: 'DELETE' }).then(ok)
  },

  // Streams assistant tokens. Calls onChunk for each piece; resolves with final stats.
  async chat(
    payload: {
      model: string
      messages: { role: string; content: string; images?: string[]; attachments?: Attachment[] }[]
      system?: string
      temperature?: number
      max_tokens?: number
      think?: boolean
      tools?: boolean
      conversation_id?: string
      regenerate?: boolean
    },
    onChunk: (c: ChatChunk) => void,
    signal?: AbortSignal,
  ): Promise<ChatChunk['stats'] | undefined> {
    const res = await fetch(`${BASE}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal,
    })
    if (!res.ok || !res.body) {
      const text = await res.text().catch(() => '')
      onChunk({ error: text || `API ${res.status}` })
      return undefined
    }
    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let stats: ChatChunk['stats']
    let finished = false // saw a `done` or `error` event
    for (;;) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''
      for (const line of lines) {
        const trimmed = line.trim()
        if (!trimmed.startsWith('data:')) continue
        const data = trimmed.slice(5).trim()
        if (!data) continue
        let chunk: ChatChunk
        try {
          chunk = JSON.parse(data) as ChatChunk
        } catch {
          continue // ignore a damaged line; the end-of-stream check still applies
        }
        if (chunk.done || chunk.error) finished = true
        if (chunk.stats) stats = chunk.stats
        onChunk(chunk)
      }
    }
    if (!finished) onChunk({ error: 'The reply was interrupted before it finished.', code: 'interrupted' })
    return stats
  },

  persistAssistant(conversationId: string, content: string,
                   thinking?: string | null, tools?: ToolCall[] | null,
                   replaceLast = false): Promise<void> {
    return fetch(`${BASE}/api/chat/persist`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        conversation_id: conversationId, content, thinking,
        tools: tools && tools.length ? tools : null,
        replace_last: replaceLast,
      }),
    }).then(ok)
  },

  search(q: string): Promise<SearchResult[]> {
    return fetch(`${BASE}/api/search?q=${encodeURIComponent(q)}`).then(r => json<SearchResult[]>(r))
  },

  exportUrl(conversationId: string, format: 'md' | 'html'): string {
    return `${BASE}/api/conversations/${conversationId}/export?format=${format}`
  },

  upload(file: File): Promise<Attachment> {
    const form = new FormData()
    form.append('file', file)
    return fetch(`${BASE}/api/upload`, { method: 'POST', body: form }).then(r => json(r))
  },

  // --- Projects (Phase 4) ---
  projects(): Promise<Project[]> {
    return fetch(`${BASE}/api/projects`).then(r => json<Project[]>(r))
  },

  project(id: string): Promise<Project> {
    return fetch(`${BASE}/api/projects/${id}`).then(r => json<Project>(r))
  },

  createProject(name: string, description: string, systemPrompt: string, defaultSkills: string[]): Promise<Project> {
    return fetch(`${BASE}/api/projects`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, description, system_prompt: systemPrompt, default_skills: defaultSkills }),
    }).then(r => json<Project>(r))
  },

  updateProject(id: string, patch: Partial<Pick<Project, 'name' | 'description' | 'system_prompt' | 'default_skills'>>): Promise<Project> {
    return fetch(`${BASE}/api/projects/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    }).then(r => json<Project>(r))
  },

  deleteProject(id: string): Promise<void> {
    return fetch(`${BASE}/api/projects/${id}`, { method: 'DELETE' }).then(ok)
  },

  projectFiles(id: string): Promise<ProjectFile[]> {
    return fetch(`${BASE}/api/projects/${id}/files`).then(r => json<ProjectFile[]>(r))
  },

  uploadProjectFile(id: string, file: File): Promise<ProjectFile> {
    const form = new FormData()
    form.append('file', file)
    return fetch(`${BASE}/api/projects/${id}/files`, { method: 'POST', body: form }).then(r => json(r))
  },

  deleteProjectFile(id: string, fid: string): Promise<void> {
    return fetch(`${BASE}/api/projects/${id}/files/${fid}`, { method: 'DELETE' }).then(ok)
  },

  projectFileUrl(id: string, fid: string): string {
    return `${BASE}/api/projects/${id}/files/${fid}/download`
  },

  skills(): Promise<Skill[]> {
    return fetch(`${BASE}/api/skills`).then(r => json<Skill[]>(r))
  },

  skill(name: string): Promise<Skill> {
    return fetch(`${BASE}/api/skills/${name}`).then(r => json<Skill>(r))
  },

  createSkill(name: string, description: string, content: string): Promise<Skill> {
    return fetch(`${BASE}/api/skills`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, description, content }),
    }).then(r => json<Skill>(r))
  },

  updateSkill(name: string, description: string, content: string): Promise<Skill> {
    return fetch(`${BASE}/api/skills/${name}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ description, content }),
    }).then(r => json<Skill>(r))
  },

  /** Remove a message and everything after it, to send an edited version. */
  deleteMessagesFrom(convId: string, messageId: string): Promise<void> {
    return fetch(`${BASE}/api/conversations/${convId}/messages/${messageId}`, { method: 'DELETE' }).then(ok)
  },

  /** A saved image has only its URL. Sending it again needs its data. */
  async withImageData(a: Attachment): Promise<Attachment> {
    if (a.kind !== 'image' || a.b64 || !a.url) return a
    const res = await fetch(a.url)
    if (!res.ok) throw new Error(`Could not load ${a.name}`)
    const blob = await res.blob()
    const dataUrl = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(reader.result as string)
      reader.onerror = () => reject(reader.error)
      reader.readAsDataURL(blob)
    })
    return { ...a, data_url: dataUrl, b64: dataUrl.slice(dataUrl.indexOf(',') + 1) }
  },

  deleteSkill(name: string): Promise<void> {
    return fetch(`${BASE}/api/skills/${name}`, { method: 'DELETE' }).then(ok)
  },
}
