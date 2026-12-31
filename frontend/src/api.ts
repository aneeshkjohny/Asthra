// Asthra API client — all calls go to the local FastAPI backend. It talks to Ollama, and to
// Hugging Face when somebody searches for a model there.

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
  program?: 'ollama' | 'onnx' | 'sd' // what runs it
  steps?: number // that are usual, for making pictures
}

/** A model that Asthra keeps and runs itself. It can `detect`, `outline` or `depth`, or that is not known. */
export interface OnnxModel extends Model {
  program: 'onnx'
  names: string[] // of the objects, in the order of the model
  kinds: number // how many it knows, or 0
  assumed: boolean // the names are not from its file
}

/** A program that does not come with Asthra, and is downloaded only when somebody asks for it. */
export interface Program {
  name: string
  does: string
  maker: string
  licence: string
  page: string // its address on the internet
  version: string // the one that Asthra downloads
  size: number // bytes, 0 if there is none for this computer
  unpacked: number
  installed: string // the version that is there, or nothing
  own: string // where a build of one's own is, which is used instead
  lacking: string // why it cannot be used on this computer, or nothing
}

/** A model that Asthra downloads and keeps itself, with all the files that it needs. All numbers are bytes. */
export interface KeptModel {
  name: string // hf.co/publisher/model:file
  licence: string
  size: number
  missing: number // what would be downloaded: other models can share a file
  removable: number // what would be free without it
  installed: boolean
}

/** What such a model is for. */
export type Kept = 'pictures' | 'speech' // the first also for video

export interface PictureModel extends KeptModel {
  kind: string // such as "Z-Image"
  makes: 'pictures' | 'video'
  steps: number // that are usual
  memory: number // of the graphics card
}

export interface SpeechModels {
  models: KeptModel[]
  lacking: string // why this computer cannot run any of them, or nothing
}

export interface PictureModels {
  models: PictureModel[]
  lacking: string // why this computer cannot run any of them, or nothing
  ready: boolean // the program that runs them is there
}

/** A model on its way to the model server. */
export interface Download {
  id: string
  name: string
  state: 'running' | 'done' | 'failed'
  done: number // bytes
  total: number // 0 until it is known
  left: number | null // seconds
  error: string
}

export interface SuggestedModel {
  name: string
  why: string
  gb: number
  capabilities: string[]
  tests: string // "38 of 45" of Asthra's own, or nothing
}

export interface ModelVersion { name: string; label: string; size: number; balanced: boolean }

/** A published result of a model, as a share of 100. */
export interface Score { name: string; about: string; value: number; source: string }

/** A model on Hugging Face. */
export interface HubModel {
  id: string
  downloads: number
  likes: number
  restricted: boolean // its publisher has to agree first
  capabilities: string[]
  parameters: number // 0 if it is not known, as the next
  context: number // tokens
}

/** What the computer has that the models run on. Nothing is known of another computer. */
export interface Device {
  here: boolean
  memory: number // bytes
  cards: { name: string; memory: number }[]
  shared: boolean // its graphics part uses the same memory
}

export interface RepoVersions extends HubModel {
  licence: string
  scores: Score[]
  scores_of: string // the original, which this is a smaller version of
  split: number // versions that Ollama cannot download, because they are in several files
  pictures: PictureNeeds | null // of a model that makes pictures or video
  speech: boolean // it writes down what is said
  versions: ModelVersion[]
}

/** What a model for pictures or video needs besides its own file. */
export interface PictureNeeds {
  kind: string // empty if Asthra does not know it
  known: string[] // the kinds that it knows
  besides: number // bytes that would be downloaded as well
  room: number // memory of the graphics card, besides the size of the file
}

/** One of the three: a name that Ollama can try, a model on Hugging Face, or what a search found there. */
export interface FoundModels {
  // In the Ollama library, or not public on Hugging Face. What is not known is 0 or empty.
  named: Pick<Model, 'name' | 'parameter_size' | 'capabilities'> & { size: number; tests: string } | null
  repo: RepoVersions | null
  models: HubModel[]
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
  data_url?: string
  text?: string
}

export interface ToolCall {
  name: string
  args?: Record<string, unknown>
  result?: string
}

/** What the model was given of a file that is too long to give whole. */
export interface Source {
  name: string
  /** Counted from 1. Empty if the file has none. */
  pages: number[]
  /** This many parts, of so many. */
  parts: number
  of: number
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
  sources?: Source[]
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

export interface Stats {
  duration_s: number
  eval_count: number
  eval_duration_s: number
  prompt_eval_count: number
  picture_s?: number // for finding objects: how long the model took for one picture
  steps?: number // for making pictures and video
  cooling_s?: number // the same: how much of the time the graphics card had to cool down
  sound_s?: number // for transcribing: how long the sound is
  language?: string // the same: its code
}

/** Something that a model found in a picture. */
export interface FoundObject {
  name: string
  score?: number // how certain the model is of a single object, from 0 to 1
  share?: number // of the picture, if the model does not tell the objects of a kind apart
  box: [left: number, top: number, width: number, height: number] // as shares of the picture
  shape?: string // a PNG (as base64) of the size of the box, in which the rest is transparent
}

/** The events of a reply, as docs/reply-stream.md describes them. */
export type ReplyEvent =
  /** What the server is doing before the reply starts. Not part of the reply. */
  | { type: 'status'; text: string }
  /** Something the model will not get to read for this reply. */
  | { type: 'warning'; text: string }
  /** The parts of long files that the model gets to read for this reply. */
  | { type: 'sources'; files: Source[] }
  | { type: 'delta'; text: string }
  | { type: 'thinking'; text: string }
  | { type: 'tool'; name: string; args?: Record<string, unknown>; result?: string }
  /** What a model found in one of the pictures, the most certain first. */
  | { type: 'objects'; picture: string; items: FoundObject[] }
  /** How far away everything in one of the pictures is: a grey PNG (as base64), in which the nearest point is white. */
  | { type: 'depth'; picture: string; map: string }
  /** A sentence in a sound, with the seconds between which it is said. */
  | { type: 'heard'; from: number; to: number; text: string }
  /** The test goes on when this page is closed. This is how to stop it. */
  | { type: 'started'; test: string }
  /** The ID of a picture or video that was made. */
  | { type: 'made'; file: string }
  | { type: 'done'; reason: string; stats?: Stats; run?: string }
  | { type: 'error'; text: string; code: string; status?: number }

/** How a sound is transcribed. */
export interface HearOptions {
  /** Its code, such as "en". Without it, the model finds out. */
  language?: string
}

/** What a review looks for, and how. */
export interface ReviewOptions {
  /** In place of the usual ones, if they were changed. */
  instructions?: string
  kinds: ('bug' | 'security' | 'speed' | 'clarity')[]
  depth: 'serious' | 'normal' | 'thorough'
  /** Without them, all lines. */
  first_line?: number
  last_line?: number
}

/** How pictures are made. */
export interface DrawOptions {
  shape: 'square' | 'landscape' | 'portrait'
  count: number
  /** Without it, what is usual for the model. */
  steps?: number
  seed: number
}

/** How a video is made. */
export interface FilmOptions extends Omit<DrawOptions, 'count'> {
  seconds: number
}

/** How long a video took earlier. */
export interface FilmTime {
  model: string
  seconds: number // of video
  steps: number
  duration_s: number
}

/** What is given to a model in the playground. */
export interface RunInput {
  task: 'make' | 'review' | 'picture' | 'detect' | 'outline' | 'depth' | 'draw' | 'film' | 'transcribe'
  /** What to make or to show, the code to review, or the question about the picture. Empty for finding objects. */
  text: string
  /** The ID of an uploaded one. */
  picture?: string
  /** The IDs of those to find objects in. */
  pictures?: string[]
  /** The ID of an uploaded one. */
  sound?: string
  /** The name of the file with the code, if it is from one. */
  file?: string
  temperature: number
  review?: ReviewOptions
  draw?: DrawOptions
  film?: FilmOptions
  hear?: HearOptions
}

/** A test in the playground that was run before. */
export interface TestRun {
  id: string
  task: RunInput['task']
  title: string
  models: string[]
  created_at: string
}

/** A test that is running, and goes on without a page. */
export interface GoingTest {
  id: string
  task: RunInput['task']
  title: string
  model: string
  about: string // what it is doing
}

export interface TestRunDetails extends Omit<TestRun, 'models'> {
  input: Pick<RunInput, 'text' | 'picture' | 'pictures' | 'sound' | 'file'>
  settings: Pick<RunInput, 'temperature' | 'review' | 'draw' | 'film' | 'hear'>
  results: { id: string; model: string; content: string; stats: Partial<Stats> & { reason: string }; created_at: string }[]
}

const PROTOCOL = 1

const BASE = '' // same-origin; vite proxies /api in dev

async function failure(res: Response): Promise<Error> {
  const text = await res.text().catch(() => '')
  let detail: unknown
  try {
    detail = JSON.parse(text).detail
  } catch {
    // not JSON: show the body as it is
  }
  // The server's own sentence, such as why a file was refused.
  return new Error(typeof detail === 'string' ? detail : `API ${res.status}: ${text || res.statusText}`)
}

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) throw await failure(res)
  return res.json()
}

/** For calls with no response body we need: fail loudly on an HTTP error. */
async function ok(res: Response): Promise<void> {
  if (!res.ok) throw await failure(res)
}

const sending = (method: string, body: unknown): RequestInit =>
  ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

/** Read the events of a reply until it ends. Rejects if the server refused what was asked. */
async function follow(res: Response, onEvent: (event: ReplyEvent) => void): Promise<void> {
  if (!res.ok || !res.body) throw await failure(res)
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let started = false
  let finished = false // saw a `done` or `error` event
  for (;;) {
    const { value, done } = await reader.read().catch(() => ({ value: undefined, done: true }))
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() ?? ''
    for (const line of lines) {
      const trimmed = line.trim()
      if (!trimmed.startsWith('data:')) continue
      const data = trimmed.slice(5).trim()
      if (!data) continue
      let event: ReplyEvent & { protocol?: number }
      try {
        event = JSON.parse(data)
      } catch {
        continue // ignore a damaged line; the end-of-stream check still applies
      }
      if (!started && event.protocol !== PROTOCOL) { // this page is older or newer than the server
        void reader.cancel()
        onEvent({ type: 'error', code: 'protocol', text: 'Asthra was updated. Reload this page and ask again.' })
        return
      }
      started = true
      if (event.type === 'done' || event.type === 'error') finished = true
      onEvent(event)
    }
  }
  if (!finished) onEvent({ type: 'error', code: 'interrupted', text: 'The reply was interrupted before it finished.' })
}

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

  removeModel(name: string): Promise<void> {
    return fetch(`${BASE}/api/models?name=${encodeURIComponent(name)}`, { method: 'DELETE' }).then(ok)
  },

  /** These are there without Ollama too. */
  onnxModels(): Promise<OnnxModel[]> {
    return fetch(`${BASE}/api/models/onnx`).then(r => json<OnnxModel[]>(r))
  },

  describeOnnxModel(name: string, does: string, names: string[]): Promise<void> {
    return fetch(`${BASE}/api/models/onnx?name=${encodeURIComponent(name)}`, sending('PUT', { does, names })).then(ok)
  },

  removeOnnxModel(name: string): Promise<void> {
    return fetch(`${BASE}/api/models/onnx?name=${encodeURIComponent(name)}`, { method: 'DELETE' }).then(ok)
  },

  suggestedModels(): Promise<SuggestedModel[]> {
    return fetch(`${BASE}/api/models/suggested`).then(r => json<SuggestedModel[]>(r))
  },

  /** The computer that Ollama is on, or `this` one. */
  device(ofThis = false): Promise<Device> {
    return fetch(`${BASE}/api/models/device${ofThis ? '?this=true' : ''}`).then(r => json<Device>(r))
  },

  findModels(text: string): Promise<FoundModels> {
    return fetch(`${BASE}/api/models/find?q=${encodeURIComponent(text)}`).then(r => json<FoundModels>(r))
  },

  /** `lacking`: why this computer cannot run them, or nothing. */
  pictureModels(): Promise<PictureModels> {
    return fetch(`${BASE}/api/models/pictures`).then(r => json<PictureModels>(r))
  },

  speechModels(): Promise<SpeechModels> {
    return fetch(`${BASE}/api/models/speech`).then(r => json<SpeechModels>(r))
  },

  installKept(kept: Kept, name: string): Promise<void> {
    return fetch(`${BASE}/api/models/${kept}?name=${encodeURIComponent(name)}`, { method: 'POST' }).then(ok)
  },

  removeKept(kept: Kept, name: string): Promise<void> {
    return fetch(`${BASE}/api/models/${kept}?name=${encodeURIComponent(name)}`, { method: 'DELETE' }).then(ok)
  },

  programs(): Promise<Program[]> {
    return fetch(`${BASE}/api/programs`).then(r => json<Program[]>(r))
  },

  installProgram(name: string): Promise<void> {
    return fetch(`${BASE}/api/programs/${encodeURIComponent(name)}`, { method: 'POST' }).then(ok)
  },

  removeProgram(name: string): Promise<void> {
    return fetch(`${BASE}/api/programs/${encodeURIComponent(name)}`, { method: 'DELETE' }).then(ok)
  },

  downloads(): Promise<Download[]> {
    return fetch(`${BASE}/api/models/downloads`).then(r => json<Download[]>(r))
  },

  download(name: string): Promise<void> {
    return fetch(`${BASE}/api/models/downloads`, sending('POST', { name })).then(ok)
  },

  dropDownload(id: string): Promise<void> {
    return fetch(`${BASE}/api/models/downloads/${id}`, { method: 'DELETE' }).then(ok)
  },

  /** Not with fetch, which cannot say how much of a file has been sent. */
  addOwnModel(kind: 'own' | 'onnx', name: string, file: File, onProgress: (sent: number) => void, stop: AbortSignal): Promise<Response> {
    return new Promise((resolve, reject) => {
      const request = new XMLHttpRequest()
      request.open('POST', `${BASE}/api/models/${kind}?name=${encodeURIComponent(name)}`)
      request.upload.onprogress = e => onProgress(e.loaded)
      request.onload = () => {
        const answer = new Response(request.responseText, { status: request.status })
        ok(answer.clone()).then(() => resolve(answer), reject)
      }
      request.onerror = () => reject(new Error('The file could not be sent. Is Asthra still running?'))
      request.onabort = () => reject(new Error('Cancelled'))
      stop.addEventListener('abort', () => request.abort())
      request.send(file)
    })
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

  /**
   * Add a message to a chat, or have the last one answered again, and follow the reply. The server
   * saves both, whatever happens here. Rejects if the message was not taken: then nothing changed.
   */
  async turn(
    conversationId: string,
    turn: {
      content?: string
      attachments?: Attachment[]
      replaces?: string // an edited message: this one takes its place, and all after it goes
      regenerate?: boolean
      model: string
      think: boolean
      tools: boolean
    },
    onEvent: (event: ReplyEvent) => void,
    signal?: AbortSignal,
  ): Promise<void> {
    return follow(await fetch(`${BASE}/api/conversations/${conversationId}/turns`, { ...sending('POST', turn), signal }), onEvent)
  },

  /** Give an input to a model, outside of any chat, and follow its result. Hanging up ends it. */
  async run(input: RunInput & { model: string }, onEvent: (event: ReplyEvent) => void, signal?: AbortSignal): Promise<void> {
    return follow(await fetch(`${BASE}/api/playground/runs`, { ...sending('POST', input), signal }), onEvent)
  },

  /** What a model would be told for such a review, and the usual part of it that can be changed. */
  reviewInstructions(options: ReviewOptions, signal?: AbortSignal): Promise<{ usual: string; whole: string }> {
    return fetch(`${BASE}/api/playground/instructions`, { ...sending('POST', options), signal }).then(r => json<{ usual: string; whole: string }>(r))
  },

  /** Give the same input to another model. */
  async addResult(run: string, model: string, onEvent: (event: ReplyEvent) => void, signal?: AbortSignal): Promise<void> {
    return follow(await fetch(`${BASE}/api/playground/runs/${run}/results`, { ...sending('POST', { model }), signal }), onEvent)
  },

  /** The tests that are running and go on when this page is closed. */
  goingTests(): Promise<GoingTest[]> {
    return fetch(`${BASE}/api/playground/tests`).then(r => json<GoingTest[]>(r))
  },

  /** How long earlier videos took, the newest first. */
  filmTimes(): Promise<FilmTime[]> {
    return fetch(`${BASE}/api/playground/times`).then(r => json<FilmTime[]>(r))
  },

  /** Resolves once it has ended. */
  stopTest(id: string): Promise<void> {
    return fetch(`${BASE}/api/playground/tests/${id}/stop`, { method: 'POST' }).then(ok)
  },

  /** The latest ones, without their input and results. */
  testRuns(): Promise<TestRun[]> {
    return fetch(`${BASE}/api/playground/runs`).then(r => json<TestRun[]>(r))
  },

  testRun(id: string): Promise<TestRunDetails> {
    return fetch(`${BASE}/api/playground/runs/${id}`).then(r => json<TestRunDetails>(r))
  },

  deleteTestRun(id: string): Promise<void> {
    return fetch(`${BASE}/api/playground/runs/${id}`, { method: 'DELETE' }).then(ok)
  },

  /** End the reply that is being written. What there is of it is saved. */
  stopReply(conversationId: string): Promise<void> {
    return fetch(`${BASE}/api/conversations/${conversationId}/stop`, { method: 'POST' }).then(ok)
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

  /** A WAV file with one channel, 16,000 values a second and 16 bits, for the playground. */
  uploadSound(sound: Blob): Promise<{ id: string; seconds: number }> {
    const form = new FormData()
    form.append('file', sound, 'sound.wav')
    return fetch(`${BASE}/api/upload/sound`, { method: 'POST', body: form }).then(r => json(r))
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

  deleteSkill(name: string): Promise<void> {
    return fetch(`${BASE}/api/skills/${name}`, { method: 'DELETE' }).then(ok)
  },
}
