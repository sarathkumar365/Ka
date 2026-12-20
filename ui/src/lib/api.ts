import { onUnauthorized, rememberUser } from '../features/auth/session'
import type { AttachmentRef } from '../features/chat/state'

/** fetch itself failed: no response at all (offline, server down, connection dropped). */
export class NetworkError extends Error {}

export class ApiError extends Error {
  status: number
  detail: string
  constructor(status: number, detail: string) {
    super(detail)
    this.status = status
    this.detail = detail
  }
}

/** FastAPI sends `detail` as text, or for a failed body check as a list of `{msg}` items. */
export function detailText(body: unknown, fallback: string): string {
  const d = (body as { detail?: unknown } | null)?.detail
  if (typeof d === 'string') return d
  if (Array.isArray(d) && d.length) {
    const msg = (d[0] as { msg?: unknown }).msg
    if (typeof msg === 'string') return msg.replace(/^Value error, /, '')
  }
  return fallback
}

export async function readDetail(res: Response): Promise<string> {
  try {
    return detailText(await res.json(), res.statusText)
  } catch {
    return res.statusText
  }
}

export const GENERIC = 'Something went wrong. Try again.'

/** The one line a person sees for any failure: the server's own words for a refusal (4xx), a plain
 *  line for a lost connection, and the generic line for everything else. Never a developer message. */
export function errorText(err: unknown): string {
  if (err instanceof ApiError) return err.status < 500 ? err.detail : GENERIC
  if (err instanceof NetworkError) return 'Connection lost.'
  return GENERIC
}

/** fetch, but a failure to get any response is a NetworkError; a caller's own abort passes through. */
export async function send(url: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(url, init)
  } catch (e) {
    if (e instanceof TypeError) throw new NetworkError(e.message)
    throw e
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await send(`/api${path}`, {
    ...init,
    headers: init?.body ? { 'content-type': 'application/json' } : undefined,
  })
  if (res.status === 401 && !path.startsWith('/auth/')) onUnauthorized()
  if (!res.ok) {
    throw new ApiError(res.status, await readDetail(res))
  }
  return res.json() as Promise<T>
}

export type ConversationRow = { id: string; title: string; started_at: string; last_at: string }
export type Rating = { rating: 'up' | 'down'; note?: string | null }
/** One item of a saved chat (`GET /api/conversations/{id}`), in the order the model produced it. */
export type HistoryItem =
  | { kind: 'user'; text: string; id?: number; attachments?: AttachmentRef[] }
  | { kind: 'assistant'; text: string; id?: number; feedback?: Rating | null }
  | { kind: 'tool'; name: string; args: Record<string, unknown>; result: string | null }
export type MemoryRow = {
  kind: 'memory'
  id: number
  type: 'fact' | 'preference' | 'rule'
  text: string
  old: string | null
  source: string | null
  created_at: string
}
type BundleItem = { id: string; label: string; detail: string; selected: boolean }
export type BundleRow = {
  kind: 'bundle'
  id: number
  title: string
  section: 'basics' | 'education' | 'domains' | 'job' | 'highlights' | 'categories' | 'types'
  blocked: string | null
  note: string | null
  needs: number[]
  ready: boolean
  items: BundleItem[]
  source: string | null
  created_at: string
}
export type StatementRow = {
  kind: 'statement'
  id: number
  file: string
  statement_id: string
  account: string
  period_start: string
  period_end: string
  rows: number
  money_in: string // Decimal as text: never parsed to a number
  money_out: string
  checks: string[]
  unknown_merchants: number
  already_imported: boolean
  source: string | null
  created_at: string
}
export type ToolWriteRow = {
  kind: 'tool_write'
  id: number
  tool: string
  summary: string
  diff: string
  run_id: number | null
  after_untrusted: boolean
  source: string | null
  created_at: string
}
export type AlertRow = {
  kind: 'alert'
  id: number
  title: string
  detail: string
  source: string | null
  created_at: string
}
export type PendingRow = MemoryRow | BundleRow | StatementRow | ToolWriteRow | AlertRow
export type AuthStatus = {
  user: string | null
  username: string | null
  min_password: number
  username_rule: string
  /** false once the first account exists, unless the owner opened sign-up */
  signup: boolean
}
export type TaskRun = {
  id: number
  task_id: string
  started_at: string
  finished_at: string | null
  status: 'running' | 'ok' | 'stopped' | 'failed' | 'skipped'
  reason: string
  model_calls: number
  tool_calls: number
  cost_usd: string
  result: Record<string, unknown>
}
export type Trigger =
  | { type: 'interval' | 'folder'; minutes: number; source?: string }
  | { type: 'cron'; hour: number; minute: number; day_of_week?: string }
export type LoopTask = {
  id: string
  name: string
  kind: 'builtin' | 'agent'
  builtin: string | null
  trigger: Trigger
  brief: string
  toolkits: string[]
  mode: 'shadow' | 'direct'
  status: 'active' | 'paused'
  created_by: 'code' | 'ui' | 'ka'
  created_at: string
  last_checkin: string | null
  last_run: TaskRun | null
  approved: number
  rejected: number
}
export type NewLoop = { name: string; brief: string; trigger: Trigger; toolkits: string[] }
/** One thing Ka reads in an onboarding job (basics, a file, an assistant's export). */
export type PartState = 'waiting' | 'reading' | 'done' | 'failed'
export type IntakeJob = {
  id: string
  kind: 'documents' | 'memory' | 'onboarding'
  status: 'queued' | 'running' | 'done' | 'failed'
  step: string
  message: string
  result: {
    cards?: number
    jobs?: number
    highlights?: number
    memories?: number
    skipped?: string[]
    warnings?: string[]
    parts?: { label: string; state: PartState }[]
  }
  created_at: string
}
export type ActivityRow = {
  id: number
  at: string
  kind: 'read' | 'change' | 'pending' | 'error' | 'sheet' | 'extraction' | 'loop' | 'blocked'
  text: string
  conversation_id: string | null
}
export type OnboardingStatus = { needed: boolean; reason: string }
type GoogleStatus = {
  connected: boolean
  email: string | null
  drive_sync: { at: string; new?: number; skipped?: string[]; error?: string } | null
  sheet: { at: string; ok?: boolean; error?: string } | null
}
export type Settings = {
  models: Record<string, { provider: string; model: string }>
  flags: Record<string, boolean>
  flag_info: { name: string; description: string; on: boolean }[]
  loops_paused: boolean
  /** speech-to-text can run: the mic shows only then */
  voice_ready: boolean
  google: GoogleIds
  routing: Routing | null
}

export type Routing = {
  mode: 'vendor' | 'local_first' | 'local_only'
  local: { model: string; base_url: string } | null
  detected: { name: string; base_url: string; models: string[] }[]
  fallbacks: Record<string, { count: number; last_reason: string }>
}

export type GoogleIds = { drive_folder_id: string | null; sheet_id: string | null }

/** One model the chat picker offers (`GET /api/models`); `none` in `efforts` only when it can turn thinking off. */
export type ModelInfo = {
  id: string
  name: string
  vision: boolean
  efforts: string[]
  default_effort: string | null
  can_turn_off: boolean
}
/** `enabled` is false in the local modes: the picker hides and the list holds only the default. */
export type ModelList = { default: { model: string | null; effort: string | null }; models: ModelInfo[]; enabled: boolean }

export const keys = {
  conversations: ['conversations'] as const,
  pending: ['pending'] as const,
  activity: ['activity'] as const,
  settings: ['settings'] as const,
  models: ['models'] as const,
  onboarding: ['onboarding'] as const,
  google: ['google'] as const,
  intake: (id: string) => ['intake', id] as const,
  auth: ['auth'] as const,
  loops: ['loops'] as const,
  runs: (id: string) => ['loops', id, 'runs'] as const,
}

const post = (path: string, body?: unknown) =>
  call<Record<string, unknown>>(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined })

/** Rate one Ka reply; sending again overwrites the earlier rating or adds a note. */
export async function sendFeedback(messageId: number, rating: 'up' | 'down', note?: string): Promise<void> {
  await post('/feedback', { message_id: messageId, rating, ...(note ? { note } : {}) })
}

export const api = {
  conversations: () => call<ConversationRow[]>('/conversations'),
  /** `model` and `effort` are the chat's effective choice; null is the default. */
  conversation: (id: string) =>
    call<{ id: string; items: HistoryItem[]; model: string | null; effort: string | null }>(`/conversations/${id}`),
  models: () => call<ModelList>('/models'),
  pending: () => call<PendingRow[]>('/pending'),
  approvePending: (id: number, selected?: string[]) =>
    post(`/pending/${id}/approve`, selected ? { selected } : undefined) as Promise<{ result: string }>,
  rejectPending: (id: number) => post(`/pending/${id}/reject`),
  activity: () => call<ActivityRow[]>('/activity'),
  settings: () => call<Settings>('/settings'),
  googleStatus: () => call<GoogleStatus>('/google/status'),
  googleSync: () => call<{ new: number; skipped: string[] }>('/google/sync', { method: 'POST' }),
  googlePush: () => post('/google/push'),
  googleDisconnect: () => post('/google/disconnect'),
  googleSave: (ids: GoogleIds) =>
    call<{ ok: boolean }>('/google/settings', { method: 'PUT', body: JSON.stringify(ids) }),
  onboardingStatus: () => call<OnboardingStatus>('/onboarding/status'),
  intakeJob: (id: string) => call<IntakeJob>(`/intake/${id}`),
  async sendOnboarding(form: FormData): Promise<{ job_id: string }> {
    const res = await send('/api/intake/onboarding', { method: 'POST', body: form })
    if (res.status === 401) onUnauthorized()
    if (!res.ok) {
      throw new ApiError(res.status, await readDetail(res))
    }
    return res.json()
  },
  /** One recorded clip to its text; the chat stream sends the text as usual. */
  async transcribe(blob: Blob, signal?: AbortSignal): Promise<{ text: string }> {
    const ext = blob.type.includes('webm') ? 'webm' : 'mp4'
    const form = new FormData()
    form.append('audio', blob, `voice.${ext}`)
    const res = await send('/api/voice/transcribe', { method: 'POST', body: form, signal })
    if (res.status === 401) onUnauthorized()
    if (!res.ok) {
      throw new ApiError(res.status, await readDetail(res))
    }
    return res.json()
  },
  /** One picked file to its attachment id; the chat call carries the ids. */
  async uploadAttachment(file: Blob, name: string): Promise<AttachmentRef> {
    const form = new FormData()
    form.append('file', file, name)
    const res = await send('/api/attachments', { method: 'POST', body: form })
    if (res.status === 401) onUnauthorized()
    if (!res.ok) {
      throw new ApiError(res.status, await readDetail(res))
    }
    const body = (await res.json()) as AttachmentRef
    return { id: body.id, kind: body.kind, name: body.name }
  },
  answerApproval: (id: string, approve: boolean) => post(`/approvals/${id}`, { approve }),
  authStatus: () =>
    call<AuthStatus>('/auth/status').then((s) => {
      rememberUser(s.username)
      return s
    }),
  login: (username: string, password: string) => post('/auth/login', { username, password }),
  signup: (username: string, password: string) => post('/auth/signup', { username, password }),
  logout: () => post('/auth/logout'),
  loops: () => call<LoopTask[]>('/loops'),
  createLoop: (body: NewLoop) => post('/loops', body) as Promise<LoopTask>,
  updateLoop: (id: string, body: Partial<Pick<LoopTask, 'status' | 'mode'>>) =>
    call<LoopTask>(`/loops/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteLoop: (id: string) => call<{ ok: boolean }>(`/loops/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  runLoop: (id: string) => post(`/loops/${encodeURIComponent(id)}/run`) as Promise<{ started: true }>,
  loopRuns: (id: string) => call<TaskRun[]>(`/loops/${encodeURIComponent(id)}/runs`),
  setLoopsPaused: (paused: boolean) =>
    call<{ paused: boolean }>('/loops/paused', { method: 'PUT', body: JSON.stringify({ paused }) }),
}
