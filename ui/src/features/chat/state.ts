import type { HistoryItem } from '../../lib/api'
import { GENERIC } from '../../lib/api'
import { S } from '../../lib/strings'

export type ChatEvent =
  | { type: 'conversation'; id: string; messageId?: number }
  | { type: 'tool_call'; name: string; args: Record<string, unknown> }
  | { type: 'tool_result'; name: string; result: string }
  | { type: 'approval'; approvalId: string; summary: string; diff: string }
  /** a piece of the reply as the model writes it (flag `streaming`) */
  | { type: 'delta'; text: string }
  /** the text streamed in this step came before tool calls: a lead-in, not the answer */
  | { type: 'draft_end' }
  | { type: 'answer'; text: string; messageId?: number }
  | { type: 'stopped'; text: string }
  | { type: 'error'; message: string }
  | { type: 'done' }

export type AttachmentRef = { id: string; kind: 'image' | 'document'; name: string }

export type ChatItem =
  | { kind: 'user'; text: string; attachments?: AttachmentRef[]; messageId?: number }
  | {
      kind: 'assistant'
      text: string
      /** the one source of truth for whether Ka is still writing this reply */
      status: ReplyStatus
      /** lead-in text before tool calls: drawn in the turn's activity row */
      step?: true
      /** a reply that arrived on this screen: its row key, so an edit's new reply never reuses an old row */
      rid?: number
      messageId?: number
      feedback?: { rating: 'up' | 'down'; note?: string | null } | null
    }
  | { kind: 'tool'; name: string; args: Record<string, unknown>; result?: string }
  | { kind: 'approval'; approvalId: string; summary: string; diff: string; decision?: 'yes' | 'no' }
  | { kind: 'notice'; text: string }

export type ReplyStatus = 'arriving' | 'done' | 'stopped'
export type Phase = 'idle' | 'thinking' | 'searching' | 'answering' | 'waiting'
/** epoch: bumped on every load, so row keys of the next chat never reuse the last chat's rows.
 *  seq: the last `rid` given to a reply that arrived here; never reset. */
type ChatState = { items: ChatItem[]; phase: Phase; conversationId: string | null; epoch: number; seq: number }
export type ChatAction =
  | ChatEvent
  | { type: 'send'; text: string; attachments?: AttachmentRef[] }
  | { type: 'decide'; approvalId: string; approve: boolean }
  /** resend the user message at `index` with new text: it and everything after it go */
  | { type: 'edit'; index: number; text: string; attachments?: AttachmentRef[] }
  /** `notice`: an error to keep under the history, e.g. after a refused edit reloads the chat */
  | { type: 'load'; conversationId: string | null; items: ChatItem[]; notice?: string }

/** Edit changes text only, so a files-only message has nothing to edit; an unsaved one has no id yet. */
export function editable(it: ChatItem): it is Extract<ChatItem, { kind: 'user' }> & { messageId: number } {
  return it.kind === 'user' && it.messageId !== undefined && it.text.trim() !== ''
}

/** A saved chat's items as the transcript holds them. */
export function fromHistory(items: HistoryItem[]): ChatItem[] {
  return items.map((i) => {
    if (i.kind === 'tool') return { ...i, result: i.result ?? undefined }
    if (i.kind === 'assistant') {
      // a reply cut off mid-stream was saved with the stopped note at its end
      const status: ReplyStatus = i.text.endsWith(S.replyStopped) ? 'stopped' : 'done'
      return { kind: 'assistant', text: i.text, status, messageId: i.id, feedback: i.feedback }
    }
    return { kind: 'user', text: i.text, messageId: i.id, ...(i.attachments?.length ? { attachments: i.attachments } : {}) }
  })
}

export const initialState: ChatState = { items: [], phase: 'idle', conversationId: null, epoch: 0, seq: 0 }

/** A row's React key. A reply that arrived here keys by its own id: rows are otherwise keyed by
 *  place, and an edit puts its new reply where the old one was, which would reuse that row's state. */
export function rowKey(state: ChatState, item: ChatItem, index: number): string {
  return item.kind === 'assistant' && item.rid !== undefined ? `r${item.rid}` : `${state.epoch}:${index}`
}

export function reduce(state: ChatState, a: ChatAction): ChatState {
  const add = (item: ChatItem, phase: Phase = state.phase): ChatState => ({
    ...state,
    items: [...state.items, item],
    phase,
  })
  const last = state.items.at(-1)
  const arriving = last?.kind === 'assistant' && last.status === 'arriving' ? last : null
  /** the state with the arriving reply replaced by `item` */
  const settle = (item: ChatItem, phase: Phase): ChatState => ({ ...state, items: [...state.items.slice(0, -1), item], phase })
  const userItem = (text: string, attachments?: AttachmentRef[]): ChatItem =>
    attachments?.length ? { kind: 'user', text, attachments } : { kind: 'user', text }
  switch (a.type) {
    case 'load':
      return {
        items: a.notice ? [...a.items, { kind: 'notice', text: a.notice }] : a.items,
        phase: 'idle',
        conversationId: a.conversationId,
        epoch: state.epoch + 1,
        seq: state.seq,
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
    case 'delta':
      return arriving
        ? settle({ ...arriving, text: arriving.text + a.text }, 'answering')
        : { ...add({ kind: 'assistant', text: a.text, status: 'arriving', rid: state.seq + 1 }, 'answering'), seq: state.seq + 1 }
    case 'draft_end':
      return arriving ? settle({ ...arriving, status: 'done', step: true }, 'thinking') : { ...state, phase: 'thinking' }
    case 'answer': {
      // the answer's text is the truth: it replaces whatever the deltas built
      if (arriving) return settle({ kind: 'assistant', text: a.text, messageId: a.messageId, status: 'done', rid: arriving.rid }, 'answering')
      const rid = state.seq + 1
      return { ...add({ kind: 'assistant', text: a.text, messageId: a.messageId, status: 'done', rid }, 'answering'), seq: rid }
    }
    // a turn that ends with a reply still arriving keeps its text, marked stopped, as the server
    // saved it; a stream that just ends (the server went away) says so too
    case 'stopped':
    case 'error':
    case 'done': {
      if (a.type === 'done' && !arriving) return { ...state, phase: 'idle' }
      const kept = arriving ? settle({ ...arriving, text: `${arriving.text}\n\n${S.replyStopped}`, status: 'stopped' }, 'idle') : state
      const notice = a.type === 'stopped' ? a.text : a.type === 'error' ? a.message : GENERIC
      return { ...kept, items: [...kept.items, { kind: 'notice', text: notice }], phase: 'idle' }
    }
  }
}
