import { Notice, Stats } from '../../core'
import type { StatementRow } from '../../lib/api'
import { S } from '../../lib/strings'
import { PendingCard } from './PendingCard'
import type { Decided } from './PendingPage'
import { importBlocker } from './statement'
import { useDecide } from './useDecide'

export function StatementCard({ card, onDone }: { card: StatementRow; onDone: Decided }) {
  const { decide, busy, error } = useDecide(card.id, onDone)
  const blocker = importBlocker(card)
  const T = S.pending
  return (
    <PendingCard
      icon="file"
      tone="sage"
      kind={T.statementKind}
      title={card.file}
      error={error}
      yes={{ label: T.import.label, busyLabel: T.import.busy, disabled: !!blocker }}
      no={{ label: T.skip.label, busyLabel: T.skip.busy }}
      busy={busy}
      onDecide={decide}
    >
      <Stats
        items={[
          { label: T.account, value: card.account },
          { label: T.rows, value: card.rows },
          { label: T.moneyIn, value: card.money_in },
          { label: T.moneyOut, value: card.money_out },
          { label: T.dates, value: `${card.period_start} to ${card.period_end}` },
        ]}
      />
      {card.checks.map((c) => (
        <div key={c} className="c-meta">
          {c}
        </div>
      ))}
      {card.unknown_merchants > 0 && <div className="c-meta">{T.noCategory(card.unknown_merchants)}</div>}
      {blocker && <Notice>{blocker}</Notice>}
    </PendingCard>
  )
}
