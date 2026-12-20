import type { ReactNode } from 'react'
import { Button, Card, CardActions, CardHead, Notice, type IconName } from '../../core'

type Label = { label: string; busyLabel: string }

/**
 * The frame every pending card shares: a head saying what it is, the card's own body, an error
 * line, and the decision buttons. The yes button is the primary one; `no` is left out when a
 * card can only be dismissed.
 */
export function PendingCard({
  icon,
  tone,
  kind,
  meta,
  title,
  children,
  error,
  yes,
  no,
  busy,
  onDecide,
}: {
  icon: IconName
  tone?: 'lapis' | 'sage' | 'grey'
  kind: string
  meta?: ReactNode
  title: ReactNode
  children?: ReactNode
  error: string | null
  yes: Label & { disabled?: boolean }
  no?: Label
  busy: 'yes' | 'no' | null
  onDecide: (approve: boolean) => void
}) {
  return (
    <Card className="pend">
      <CardHead icon={icon} tone={tone} title={kind} meta={meta} />
      <div className="pend-title">{title}</div>
      {children}
      {error && <Notice tone="error">{error}</Notice>}
      <CardActions>
        {no && (
          <Button
            kind="secondary"
            busy={busy === 'no'}
            busyLabel={no.busyLabel}
            disabled={busy !== null}
            onClick={() => onDecide(false)}
          >
            {no.label}
          </Button>
        )}
        <Button
          kind="primary"
          busy={busy === 'yes'}
          busyLabel={yes.busyLabel}
          disabled={yes.disabled || busy !== null}
          onClick={() => onDecide(true)}
        >
          {yes.label}
        </Button>
      </CardActions>
    </Card>
  )
}
