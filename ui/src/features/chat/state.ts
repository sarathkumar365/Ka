export type ChatEvent =
  | { type: 'conversation'; id: string; messageId?: number }
  | { type: 'tool_call'; name: string; args: Record<string, unknown> }
  | { type: 'tool_result'; name: string; result: string }
  | { type: 'approval'; approvalId: string; summary: string; diff: string }
  | { type: 'answer'; text: string; messageId?: number }
  | { type: 'stopped'; text: string }
  | { type: 'error'; message: string }
  | { type: 'done' }

export type AttachmentRef = { id: string; kind: 'image' | 'document'; name: string }

export type ChatItem =
  | { kind: 'user'; text: string; attachments?: AttachmentRef[]; messageId?: number }
  | { kind: 'assistant'; text: string; messageId?: number; feedback?: { rating: 'up' | 'down'; note?: string | null } | null }
  | { kind: 'tool'; name: string; args: Record<string, unknown>; result?: string }
  | { kind: 'approval'; approvalId: string; summary: string; diff: string; decision?: 'yes' | 'no' }
  | { kind: 'notice'; text: string }

export type Phase = 'idle' | 'thinking' | 'searching' | 'answering' | 'waiting'
type ChatState = { items: ChatItem[]; phase: Phase; conversationId: string | null }
export type ChatAction =
  | ChatEvent
  | { type: 'send'; text: string; attachments?: AttachmentRef[] }
  | { type: 'decide'; approvalId: string; approve: boolean }
  /** resend the user message at `index` with new text: it and everything after it go */
  | { type: 'edit'; index: number; text: string; attachments?: AttachmentRef[] }
  /** `notice`: an error to keep under the history, e.g. after a refused edit reloads the chat */
  | { type: 'load'; conversationId: string | null; items: ChatItem[]; notice?: string }

/** True while a turn runs and has no answer text yet, so the ring marks where the reply will land. */
export function pendingReply(items: ChatItem[], phase: Phase): boolean {
  if (phase !== 'thinking' && phase !== 'searching') return false
  const turn = items.slice(items.findLastIndex((x) => x.kind === 'user') + 1)
  if (items.length === 0 || items.every((x) => x.kind !== 'user')) return false
  return !turn.some((x) => x.kind === 'assistant' || x.kind === 'notice' || (x.kind === 'approval' && !x.decision))
}

/** Edit changes text only, so a files-only message has nothing to edit; an unsaved one has no id yet. */
export function editable(it: ChatItem): it is Extract<ChatItem, { kind: 'user' }> & { messageId: number } {
  return it.kind === 'user' && it.messageId !== undefined && it.text.trim() !== ''
}

export const initialState: ChatState = { items: [], phase: 'idle', conversationId: null }

export function reduce(state: ChatState, a: ChatAction): ChatState {
  const add = (item: ChatItem, phase: Phase = state.phase): ChatState => ({
    ...state,
    items: [...state.items, item],
    phase,
  })
  const userItem = (text: string, attachments?: AttachmentRef[]): ChatItem =>
    attachments?.length ? { kind: 'user', text, attachments } : { kind: 'user', text }
  switch (a.type) {
    case 'load':
      return {
        items: a.notice ? [...a.items, { kind: 'notice', text: a.notice }] : a.items,
        phase: 'idle',
        conversationId: a.conversationId,
      }
    case 'send':
      return add(userItem(a.text, a.attachments), 'thinking')
    case 'edit':
      return { ...state, items: [...state.items.slice(0, a.index), userItem(a.text, a.attachments)], phase: 'thinking' }
    case 'conversation': {
      const i = state.items.findLastIndex((x) => x.kind === 'user')
      if (a.messageId === undefined || i < 0) return { ...state, conversationId: a.id }
      const items = state.items.slice()
      items[i] = { ...(items[i] as Extract<ChatItem, { kind: 'user' }>), messageId: a.messageId }
      return { ...state, items, conversationId: a.id }
    }
    case 'tool_call':
      return add({ kind: 'tool', name: a.name, args: a.args }, 'searching')
    case 'tool_result': {
      const i = state.items.findLastIndex((x) => x.kind === 'tool' && x.name === a.name && x.result === undefined)
      if (i < 0) return state
      const items = state.items.slice()
      items[i] = { ...(items[i] as Extract<ChatItem, { kind: 'tool' }>), result: a.result }
      return { ...state, items, phase: 'thinking' }
    }
    case 'approval':
      return add({ kind: 'approval', approvalId: a.approvalId, summary: a.summary, diff: a.diff }, 'waiting')
    case 'decide':
      return {
        ...state,
        phase: 'thinking',
        items: state.items.map((x) =>
          x.kind === 'approval' && x.approvalId === a.approvalId ? { ...x, decision: a.approve ? 'yes' : 'no' } : x,
        ),
      }
    case 'answer':
      return add({ kind: 'assistant', text: a.text, messageId: a.messageId }, 'answering')
    case 'stopped':
      return add({ kind: 'notice', text: a.text }, 'idle')
    case 'error':
      return add({ kind: 'notice', text: a.message }, 'idle')
    case 'done':
      return { ...state, phase: 'idle' }
  }
}
