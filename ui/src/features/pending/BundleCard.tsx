import { useState } from 'react'
import { Checkbox, Notice } from '../../core'
import type { BundleRow } from '../../lib/api'
import { S } from '../../lib/strings'
import { canApprove, toggleItem } from './bundle'
import { PendingCard } from './PendingCard'
import type { Decided } from './PendingPage'
import { useDecide } from './useDecide'

export function BundleCard({ card, onDone }: { card: BundleRow; onDone: Decided }) {
  const [selected, setSelected] = useState(() => card.items.filter((i) => i.selected).map((i) => i.id))
  const { decide, busy, error } = useDecide(card.id, onDone, selected)
  const T = S.pending
  return (
    <PendingCard
      icon="list"
      kind={T.bundleKind[card.section]}
      title={card.title}
      error={error}
      yes={{ label: T.approveSelected.label, busyLabel: T.approveSelected.busy, disabled: !canApprove(card, selected) }}
      no={{ label: T.reject.label, busyLabel: T.reject.busy }}
      busy={busy}
      onDecide={decide}
    >
      {card.blocked && <Notice>{T.bundleBlocked(card.blocked)}</Notice>}
      {!card.ready && !card.blocked && <Notice>{T.needsDomains}</Notice>}
      <ul className="pend-lines">
        {card.items.map((it, i) => (
          <li key={it.id}>
            <Checkbox
              checked={selected.includes(it.id)}
              disabled={card.section === 'job' && i === 0}
              onChange={() => setSelected(toggleItem(selected, it.id))}
              label={
                <>
                  <span className={i === 0 && card.section === 'job' ? 'pend-strong' : undefined}>{it.label}</span>
                  {it.detail && <span className="c-meta pend-detail">{it.detail}</span>}
                </>
              }
            />
          </li>
        ))}
      </ul>
    </PendingCard>
  )
}
