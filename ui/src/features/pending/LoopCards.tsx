import { Notice } from '../../core'
import type { AlertRow, ToolWriteRow } from '../../lib/api'
import { S } from '../../lib/strings'
import { PendingCard } from './PendingCard'
import type { Decided } from './PendingPage'
import { useDecide } from './useDecide'

/** A change a scheduled task wanted to make (shadow mode). Yes re-runs it on current data. */
export function ToolWriteCard({ card, onDone }: { card: ToolWriteRow; onDone: Decided }) {
  const { decide, busy, error } = useDecide(card.id, onDone)
  const T = S.pending
  return (
    <PendingCard
      icon="loop"
      kind={T.toolWriteKind}
      title={card.summary}
      error={error}
      yes={{ label: T.approve.label, busyLabel: T.approve.busy }}
      no={{ label: T.reject.label, busyLabel: T.reject.busy }}
      busy={busy}
      onDecide={decide}
    >
      {card.diff && <div className="pend-diff">{card.diff}</div>}
      {card.after_untrusted && <Notice>{T.untrusted}</Notice>}
    </PendingCard>
  )
}

/** A stopped or missed run, or a card that has waited too long. Either button dismisses it. */
export function AlertCard({ card, onDone }: { card: AlertRow; onDone: Decided }) {
  const { decide, busy, error } = useDecide(card.id, onDone)
  const T = S.pending
  return (
    <PendingCard
      icon="alert"
      tone="grey"
      kind={T.alertKind}
      title={card.title}
      error={error}
      yes={{ label: T.gotIt.label, busyLabel: T.gotIt.busy }}
      busy={busy}
      onDecide={decide}
    >
      {card.detail && <div className="c-meta">{card.detail}</div>}
    </PendingCard>
  )
}
