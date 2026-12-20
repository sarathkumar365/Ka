import { fetchEventSource } from '@microsoft/fetch-event-source'
import { ApiError, readDetail, send } from './api'
import { onUnauthorized } from '../features/auth/session'
import type { ChatEvent } from '../features/chat/state'

type ChatRequest = {
  conversation_id: string | null
  text: string
  attachments?: string[]
  client_id?: string
  /** the picker's choice, sent only when it differs from the chat's stored one */
  model?: string
  effort?: string
  /** id of the user message this one replaces; it and everything after it are superseded */
  edit_of?: number
}

function toEvent(name: string, d: Record<string, unknown>): ChatEvent | null {
  switch (name) {
    case 'conversation':
      return { type: 'conversation', id: String(d.id), messageId: typeof d.message_id === 'number' ? d.message_id : undefined }
    case 'tool_call':
      return { type: 'tool_call', name: String(d.name), args: (d.args as Record<string, unknown>) ?? {} }
    case 'tool_result':
      return { type: 'tool_result', name: String(d.name), result: String(d.result) }
    case 'approval':
      return { type: 'approval', approvalId: String(d.approval_id), summary: String(d.summary), diff: String(d.diff ?? '') }
    case 'delta':
      return { type: 'delta', text: String(d.text) }
    case 'draft_end':
      return { type: 'draft_end' }
    case 'answer':
      return { type: 'answer', text: String(d.text), messageId: typeof d.message_id === 'number' ? d.message_id : undefined }
    case 'stopped':
      return { type: name, text: String(d.text) }
    case 'error':
      return { type: 'error', message: String(d.message) }
    case 'done':
      return { type: 'done' }
    default:
      return null
  }
}

export async function streamChat(
  body: ChatRequest,
  onEvent: (e: ChatEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  await fetchEventSource('/api/chat', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
    signal,
    fetch: send,
    openWhenHidden: true,
    async onopen(res) {
      if (res.status === 401) onUnauthorized(body.text)
      if (!res.ok) throw new ApiError(res.status, await readDetail(res))
    },
    onmessage(ev) {
      const e = toEvent(ev.event, JSON.parse(ev.data))
      if (e) onEvent(e)
    },
    onerror(err) {
      throw err // never retry: a retry would send the user's message twice
    },
  })
}
