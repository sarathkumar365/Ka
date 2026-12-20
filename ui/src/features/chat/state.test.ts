import { expect, test } from 'vitest'
import { editable, initialState, reduce, rowKey, type ChatAction, type ChatItem } from './state'
import { GENERIC } from '../../lib/api'
import { S } from '../../lib/strings'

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

test('conversation event gives the sent message its id', () => {
  const s = reduce(reduce(initialState, { type: 'send', text: 'q' }), { type: 'conversation', id: 'C-1', messageId: 7 })
  expect(s.items[0]).toMatchObject({ kind: 'user', messageId: 7 })
})
test('edit drops the message and everything after it', () => {
  const items: ChatItem[] = [
    { kind: 'user', text: 'a', messageId: 1 }, { kind: 'assistant', text: 'b', status: 'done' },
    { kind: 'user', text: 'c', messageId: 3 }, { kind: 'assistant', text: 'd', status: 'done' },
  ]
  const s = reduce({ ...initialState, items }, { type: 'edit', index: 2, text: 'c2' })
  expect(s.items.map((i) => i.kind === 'user' || i.kind === 'assistant' ? i.text : '')).toEqual(['a', 'b', 'c2'])
  expect(s.phase).toBe('thinking')
})

test('a reload after a refused edit keeps the error under the history', () => {
  const items: ChatItem[] = [{ kind: 'user', text: 'a', messageId: 1 }, { kind: 'assistant', text: 'b', status: 'done' }]
  const s = reduce(initialState, { type: 'load', conversationId: 'C-1', items, notice: "That message can't be edited." })
  expect(s.items).toEqual([...items, { kind: 'notice', text: "That message can't be edited." }])
  expect(s.phase).toBe('idle')
})
test('only a sent message with text can be edited', () => {
  expect(editable({ kind: 'user', text: 'a', messageId: 1 })).toBe(true)
  expect(editable({ kind: 'user', text: 'a' })).toBe(false)
  expect(editable({ kind: 'user', text: ' ', messageId: 2, attachments: [{ id: 'f', kind: 'image', name: 'x.png' }] })).toBe(false)
})

test('deltas build one arriving reply that answer completes', () => {
  let s = reduce(initialState, { type: 'send', text: 'hi' })
  s = reduce(s, { type: 'delta', text: 'Hel' })
  s = reduce(s, { type: 'delta', text: 'lo' })
  expect(s.items.at(-1)).toEqual({ kind: 'assistant', text: 'Hello', status: 'arriving', rid: 1 })
  expect(s.phase).toBe('answering')
  s = reduce(s, { type: 'answer', text: 'Hello.', messageId: 9 })
  expect(s.items.at(-1)).toEqual({ kind: 'assistant', text: 'Hello.', messageId: 9, status: 'done', rid: 1 })
  expect(s.items).toHaveLength(2)
})

test('draft_end turns arriving text into a step', () => {
  let s = reduce(reduce(initialState, { type: 'send', text: 'hi' }), { type: 'delta', text: 'Let me check.' })
  s = reduce(s, { type: 'draft_end' })
  expect(s.items.at(-1)).toMatchObject({ status: 'done', step: true })
  expect(s.phase).toBe('thinking')
})

test('an error mid-reply keeps the text, marked stopped', () => {
  let s = reduce(reduce(initialState, { type: 'send', text: 'hi' }), { type: 'delta', text: 'Half' })
  s = reduce(s, { type: 'error', message: 'Something went wrong. Try again.' })
  expect(s.items.at(-2)).toEqual({ kind: 'assistant', text: 'Half\n\n' + S.replyStopped, status: 'stopped', rid: 1 })
  expect(s.items.at(-1)).toEqual({ kind: 'notice', text: 'Something went wrong. Try again.' })
})

test('every load starts a new epoch, so rows of the next chat never reuse the last one\'s', () => {
  const a = reduce(initialState, { type: 'load', conversationId: 'A', items: [] })
  const b = reduce(a, { type: 'load', conversationId: 'B', items: [] })
  expect(b.epoch).toBe(a.epoch + 1)
  expect(reduce(b, { type: 'conversation', id: 'B' }).epoch).toBe(b.epoch)
})

test('a stop while a reply arrives keeps its text, marked stopped, beside the notice', () => {
  let s = reduce(initialState, { type: 'send', text: 'hi' })
  s = reduce(s, { type: 'delta', text: 'Here is what I' })
  s = reduce(s, { type: 'stopped', text: 'Stopped after 8 tool steps' })
  expect(s.items.at(-2)).toMatchObject({ kind: 'assistant', status: 'stopped', text: `Here is what I\n\n${S.replyStopped}` })
  expect(s.items.at(-1)).toMatchObject({ kind: 'notice' })
  expect(s.phase).toBe('idle')
})

test('a reply after an edit gets a row key of its own, not the old answer\'s', () => {
  let s = reduce(initialState, { type: 'load', conversationId: 'A', items: [
    { kind: 'user', text: 'q', messageId: 1 }, { kind: 'assistant', text: 'old', status: 'done', messageId: 2 },
  ] })
  const old = rowKey(s, s.items[1], 1)
  s = reduce(s, { type: 'edit', index: 0, text: 'q2' })
  s = reduce(s, { type: 'delta', text: 'new' })
  expect(rowKey(s, s.items[1], 1)).not.toBe(old)
  const arriving = rowKey(s, s.items[1], 1)
  s = reduce(s, { type: 'answer', text: 'new reply', messageId: 3 })
  expect(rowKey(s, s.items[1], 1)).toBe(arriving) // the arriving row is not remounted by its answer
})

test('a stream that ends with no answer keeps the text, marked stopped, with a notice', () => {
  let s = reduce(initialState, { type: 'send', text: 'hi' })
  s = reduce(s, { type: 'delta', text: 'Half' })
  s = reduce(s, { type: 'done' })
  expect(s.items.at(-2)).toMatchObject({ status: 'stopped', text: `Half\n\n${S.replyStopped}` })
  expect(s.items.at(-1)).toMatchObject({ kind: 'notice', text: GENERIC })
})
