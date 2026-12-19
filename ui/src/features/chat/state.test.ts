import { expect, test } from 'vitest'
import { editable, initialState, pendingReply, reduce, type ChatAction, type ChatItem } from './state'

const run = (actions: ChatAction[]) => actions.reduce(reduce, initialState)

test('a full turn builds items and walks the phases', () => {
  let s = run([{ type: 'send', text: 'hi' }])
  expect(s.phase).toBe('thinking')
  s = reduce(s, { type: 'conversation', id: 'C-1' })
  s = reduce(s, { type: 'tool_call', name: 'profile_work_history', args: {} })
  expect(s.phase).toBe('searching')
  s = reduce(s, { type: 'tool_result', name: 'profile_work_history', result: '[]' })
  s = reduce(s, { type: 'approval', approvalId: 'a1', summary: 'S', diff: 'D' })
  expect(s.phase).toBe('waiting')
  s = reduce(s, { type: 'decide', approvalId: 'a1', approve: true })
  s = reduce(s, { type: 'answer', text: 'ok' })
  expect(s.phase).toBe('answering')
  s = reduce(s, { type: 'done' })
  expect(s.phase).toBe('idle')
  expect(s.conversationId).toBe('C-1')
  expect(s.items.map((i) => i.kind)).toEqual(['user', 'tool', 'approval', 'assistant'])
  expect(s.items[1]).toMatchObject({ result: '[]' })
  expect(s.items[2]).toMatchObject({ decision: 'yes' })
})

test('send keeps attachments on the user item', () => {
  const attachments = [{ id: 'A-1', kind: 'image' as const, name: 'p.jpg' }]
  const s = reduce(initialState, { type: 'send', text: '', attachments })
  expect(s.items[0]).toEqual({ kind: 'user', text: '', attachments })
  expect(reduce(initialState, { type: 'send', text: 'hi' }).items[0]).toEqual({ kind: 'user', text: 'hi' })
})

test('an error becomes a notice and returns to idle', () => {
  const s = run([{ type: 'send', text: 'x' }, { type: 'error', message: 'no credits' }])
  expect(s.phase).toBe('idle')
  expect(s.items.at(-1)).toEqual({ kind: 'notice', text: 'no credits' })
})

test('pendingReply: on for the whole wait, off for answer, pending approval, error and idle', () => {
  const sent = run([{ type: 'send', text: 'hi' }])
  expect(pendingReply(sent.items, sent.phase)).toBe(true)
  const tool = reduce(sent, { type: 'tool_call', name: 't', args: {} })
  expect(pendingReply(tool.items, tool.phase)).toBe(true)
  const asked = reduce(tool, { type: 'approval', approvalId: 'A', summary: 's', diff: 'd' })
  expect(pendingReply(asked.items, asked.phase)).toBe(false)
  const decided = reduce(asked, { type: 'decide', approvalId: 'A', approve: true })
  expect(decided.phase).toBe('thinking')
  expect(pendingReply(decided.items, decided.phase)).toBe(true)
  const ans = reduce(decided, { type: 'answer', text: 'yo' })
  expect(pendingReply(ans.items, ans.phase)).toBe(false)
  const err = reduce(sent, { type: 'error', message: 'boom' })
  expect(pendingReply(err.items, err.phase)).toBe(false)
  const done = reduce(ans, { type: 'done' })
  expect(pendingReply(done.items, done.phase)).toBe(false)
})

test('the ring stays in the thread through tool steps until a reply comes', () => {
  const items: ChatItem[] = [{ kind: 'user', text: 'q' }, { kind: 'tool', name: 'web_search', args: {}, result: 'r' }]
  expect(pendingReply(items, 'thinking')).toBe(true)
  expect(pendingReply(items, 'searching')).toBe(true)
  expect(pendingReply([...items, { kind: 'assistant', text: 'a' }], 'thinking')).toBe(false)
})

test('conversation event gives the sent message its id', () => {
  const s = reduce(reduce(initialState, { type: 'send', text: 'q' }), { type: 'conversation', id: 'C-1', messageId: 7 })
  expect(s.items[0]).toMatchObject({ kind: 'user', messageId: 7 })
})
test('edit drops the message and everything after it', () => {
  const items: ChatItem[] = [
    { kind: 'user', text: 'a', messageId: 1 }, { kind: 'assistant', text: 'b' },
    { kind: 'user', text: 'c', messageId: 3 }, { kind: 'assistant', text: 'd' },
  ]
  const s = reduce({ ...initialState, items }, { type: 'edit', index: 2, text: 'c2' })
  expect(s.items.map((i) => i.kind === 'user' || i.kind === 'assistant' ? i.text : '')).toEqual(['a', 'b', 'c2'])
  expect(s.phase).toBe('thinking')
})

test('a reload after a refused edit keeps the error under the history', () => {
  const items: ChatItem[] = [{ kind: 'user', text: 'a', messageId: 1 }, { kind: 'assistant', text: 'b' }]
  const s = reduce(initialState, { type: 'load', conversationId: 'C-1', items, notice: "That message can't be edited." })
  expect(s.items).toEqual([...items, { kind: 'notice', text: "That message can't be edited." }])
  expect(s.phase).toBe('idle')
})
test('only a sent message with text can be edited', () => {
  expect(editable({ kind: 'user', text: 'a', messageId: 1 })).toBe(true)
  expect(editable({ kind: 'user', text: 'a' })).toBe(false)
  expect(editable({ kind: 'user', text: ' ', messageId: 2, attachments: [{ id: 'f', kind: 'image', name: 'x.png' }] })).toBe(false)
})
