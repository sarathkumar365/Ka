import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { EmptyState, Loading, PageHeader, Stats } from '../../core'
import { api, keys, type MemoryRow, type PendingRow } from '../../lib/api'
import { S } from '../../lib/strings'
import { BundleCard } from './BundleCard'
import { AlertCard, ToolWriteCard } from './LoopCards'
import { PendingCard } from './PendingCard'
import { StatementCard } from './StatementCard'
import { useDecide } from './useDecide'

export type Decided = (dir: 'yes' | 'no') => void

const EXIT_MS = 460 // longest card transition (transform 420ms) plus a frame

export function MemoryCard({ item, onDone }: { item: MemoryRow; onDone: Decided }) {
  const { decide, busy, error } = useDecide(item.id, onDone)
  const T = S.pending
  const kind = T.memoryKind[item.type]
  return (
    <PendingCard
      icon="memory"
      kind={item.old ? `${kind}, ${T.replaces}` : kind}
      meta={item.source}
      title={item.text}
      error={error}
      yes={{ label: T.approve.label, busyLabel: T.approve.busy }}
      no={{ label: T.reject.label, busyLabel: T.reject.busy }}
      busy={busy}
      onDecide={decide}
    >
      {item.old && (
        <Stats
          items={[
            { label: T.savedNow, value: item.old },
            { label: T.wouldBecome, value: item.text },
          ]}
        />
      )}
    </PendingCard>
  )
}

function Any({ row, onDone }: { row: PendingRow; onDone: Decided }) {
  if (row.kind === 'bundle') return <BundleCard card={row} onDone={onDone} />
  if (row.kind === 'statement') return <StatementCard card={row} onDone={onDone} />
  if (row.kind === 'tool_write') return <ToolWriteCard card={row} onDone={onDone} />
  if (row.kind === 'alert') return <AlertCard card={row} onDone={onDone} />
  return <MemoryCard item={row} onDone={onDone} />
}

/**
 * One card at a time, stacked in one grid cell (design): a yes leaves to the right, a no to the
 * left, and the next card rises into place. A decided card is kept for its exit after the list
 * refetch has already dropped it.
 */
export function PendingPage() {
  const { data = [], isLoading } = useQuery({
    queryKey: keys.pending,
    queryFn: api.pending,
  })
  const [exits, setExits] = useState<{ row: PendingRow; dir: 'yes' | 'no' }[]>([])
  const [decided, setDecided] = useState(0) // cards decided since this page opened, for "2 of 5"
  // arriving from onboarding, the page fades in behind the ring (see .page.arrive)
  const from = useLocation().state?.from
  const [arrive] = useState(() => from === 'onboarding')
  // Decided ids stay out of the queue for good (ids are never reused), however slow the refetch;
  // the exit element itself only lives for its animation.
  const [gone, setGone] = useState<ReadonlySet<number>>(new Set())
  const queue = data.filter((r) => !gone.has(r.id))
  const timers = useRef<number[]>([])
  useEffect(() => () => timers.current.forEach(window.clearTimeout), [])
  const stack = useRef<HTMLDivElement>(null)
  const current = queue[0]?.id
  useEffect(() => {
    // after a decision, keyboard focus moves to the next card instead of falling to the page
    if (decided) {
      const pick = (sel: string) => stack.current?.querySelector<HTMLElement>(sel)
      const cur = '.pcard[data-pos="current"] .c-acts '
      ;(pick(cur + '.c-btn-primary:not(:disabled)') ?? pick(cur + 'button:not(:disabled)') ?? pick('.c-empty'))?.focus()
    }
  }, [current, decided])
  const decide = (row: PendingRow) => (dir: 'yes' | 'no') => {
    setDecided((n) => n + 1)
    setGone((g) => new Set(g).add(row.id))
    setExits((x) => [...x, { row, dir }])
    timers.current.push(window.setTimeout(() => setExits((x) => x.filter((e) => e.row.id !== row.id)), EXIT_MS))
  }
  // One keyed list, so a decided card keeps its element (and its ticked lines) and slides out.
  const cards = [
    ...exits.map((e) => ({ row: e.row, pos: e.dir as string })),
    ...queue.map((r, i) => ({ row: r, pos: i === 0 ? 'current' : 'next' })),
  ]
  const T = S.pending
  const sub = isLoading ? '' : queue.length ? T.position(decided + 1, decided + queue.length) : T.caughtUp
  return (
    <div className={`col page${arrive ? ' arrive' : ''}`}>
      <PageHeader title={T.title} sub={sub} />
      {isLoading && <Loading label={T.loading} />}
      <div className="pstack c-bleed" ref={stack}>
        {cards.map(({ row, pos }) => (
          <div key={row.id} className="pcard" data-pos={pos} inert={pos !== 'current'}>
            <Any row={row} onDone={pos === 'current' ? decide(row) : () => {}} />
          </div>
        ))}
        {!isLoading && queue.length === 0 && (
          <div className="pempty">
            <EmptyState icon="check" title={T.emptyTitle} body={T.emptyBody} />
          </div>
        )}
      </div>
    </div>
  )
}
