import { S, toolDone, toolRunning } from '../../lib/strings'
import type { ChatItem, Phase } from './state'

export type Step = { item: ChatItem; index: number }

/** What the transcript draws: an item in place, or one activity row holding a turn's steps. */
export type Row =
  | { kind: 'item'; item: ChatItem; index: number }
  /** `turn`: index of the turn's user item, stable for the whole turn (the row's React key) */
  | { kind: 'activity'; turn: number; steps: Step[]; running: boolean; status: string }

/**
 * Folds each turn's tool steps, and the text the model wrote between them, into one row right
 * after the person's message. Approvals, notices and the answer stay in place. Grouping happens
 * here, at render time, so a saved chat and a live one look the same.
 */
export function layout(items: ChatItem[], phase: Phase): Row[] {
  const rows: Row[] = []
  let start = 0
  while (start < items.length) {
    let end = start + 1
    while (end < items.length && items[end].kind !== 'user') end++
    const turn = items.slice(start, end).map((item, k) => ({ item, index: start + k }))
    const last = end === items.length
    const lastTool = turn.findLastIndex((s) => s.item.kind === 'tool')
    // model text is a step when a tool call came after it in the same turn
    // (or the stream said so: draft_end marks it before the tool call arrives)
    const isStep = (s: Step, k: number) =>
      s.item.kind === 'tool' || (s.item.kind === 'assistant' && (k < lastTool || s.item.step === true))
    const steps = turn.filter((s, k) => k > 0 && isStep(s, k))
    const running = last && (phase === 'thinking' || phase === 'searching')
    const head = turn[0]
    rows.push({ kind: 'item', item: head.item, index: head.index })
    if (head.item.kind === 'user' && (steps.length || running)) {
      const current = steps.findLast((s) => s.item.kind === 'tool')?.item
      const status =
        phase === 'searching' && current?.kind === 'tool' ? toolRunning(current.name) : S.thinking
      rows.push({ kind: 'activity', turn: head.index, steps, running, status: running ? status : summary(steps.map((s) => s.item)) })
    }
    turn.forEach((s, k) => {
      if (k > 0 && !isStep(s, k)) rows.push({ kind: 'item', item: s.item, index: s.index })
    })
    start = end
  }
  return rows
}

/** "Searched the web, read a page · 7 steps": distinct tool steps in order, then the count. */
export function summary(items: ChatItem[]): string {
  const tools = items.filter((i): i is Extract<ChatItem, { kind: 'tool' }> => i.kind === 'tool')
  const names = [...new Set(tools.map((t) => toolDone(t.name)))]
  const text = names.map((n, i) => (i === 0 ? n : n[0].toLowerCase() + n.slice(1))).join(', ')
  return tools.length > 1 ? `${text} · ${S.steps(tools.length)}` : text
}
