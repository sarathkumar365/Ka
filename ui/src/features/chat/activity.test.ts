import { expect, test } from 'vitest'
import { layout, summary } from './activity'
import type { HistoryItem } from '../../lib/api'
import history from './history.fixture.json'
import { type ChatItem, fromHistory } from './state'

const user = (text: string): ChatItem => ({ kind: 'user', text })
const tool = (name: string, result = '[]'): ChatItem => ({ kind: 'tool', name, args: {}, result })
const say = (text: string): ChatItem => ({ kind: 'assistant', text, status: 'done' })

test('a turn folds its steps into one row right after the message, answer and approval in place', () => {
  const items: ChatItem[] = [
    user('find jobs'),
    tool('web_search'),
    say('Let me read one.'),
    tool('fetch_page'),
    { kind: 'approval', approvalId: 'a', summary: 's', diff: 'd', decision: 'yes' },
    say('Here they are.'),
  ]
  const rows = layout(items, 'idle')
  expect(rows.map((r) => r.kind)).toEqual(['item', 'activity', 'item', 'item'])
  const act = rows[1]
  if (act.kind !== 'activity') throw new Error('no activity row')
  expect(act.steps.map((s) => s.index)).toEqual([1, 2, 3])
  expect(act.running).toBe(false)
  expect(rows.slice(2).map((r) => (r.kind === 'item' ? r.index : -1))).toEqual([4, 5])
})

test('a running turn shows its row before any step, then the current step', () => {
  const thinking = layout([user('hi')], 'thinking')
  expect(thinking[1]).toMatchObject({ kind: 'activity', running: true, status: 'Thinking', steps: [] })
  const searching = layout([user('hi'), { kind: 'tool', name: 'web_search', args: {} }], 'searching')
  expect(searching[1]).toMatchObject({ running: true, status: 'Searching the web' })
})

test('a finished turn with no steps has no activity row', () => {
  expect(layout([user('hi'), say('Hello.')], 'idle').map((r) => r.kind)).toEqual(['item', 'item'])
})

test('the summary names distinct steps in order and counts them', () => {
  const steps = [tool('web_search'), tool('web_search'), tool('fetch_page'), tool('mystery_tool')]
  expect(summary(steps)).toBe('Searched the web, read a page, used mystery_tool · 4 steps')
  expect(summary([tool('profile_get')])).toBe('Read your profile')
})

test('the ring stays while Ka works after writing text between steps', () => {
  // the old ring hid as soon as any model text arrived, though tools were still running
  const rows = layout([user('hi'), say('Let me look.'), { kind: 'tool', name: 'web_search', args: {} }], 'searching')
  expect(rows[1]).toMatchObject({ kind: 'activity', running: true, status: 'Searching the web' })
  expect(rows).toHaveLength(2)
})

test('a saved chat lays out like the live one: no text between the steps and the answer', () => {
  // the exact items GET /api/conversations/{id} returns (pinned by tests/api/test_chat.py)
  const rows = layout(fromHistory(history.items as HistoryItem[]), 'idle')
  expect(rows.map((r) => r.kind)).toEqual(['item', 'activity', 'item'])
  const act = rows[1]
  if (act.kind !== 'activity') throw new Error('no activity row')
  expect(act.steps.map((s) => s.item.kind)).toEqual(['assistant', 'tool', 'assistant', 'tool'])
  expect(act.status).toBe('Searched the web, read a page · 2 steps')
  expect(rows[2]).toMatchObject({ item: { kind: 'assistant', text: 'It comes out in May.' } })
})

test('lead-in text marked as a step folds into the activity row before any tool arrives', () => {
  const items: ChatItem[] = [user('find jobs'), { kind: 'assistant', text: 'Let me check.', status: 'done', step: true }]
  const rows = layout(items, 'thinking')
  expect(rows).toHaveLength(2)
  expect(rows[1]).toMatchObject({ kind: 'activity', steps: [{ index: 1 }] })
})
