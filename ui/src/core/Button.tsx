import type { ComponentProps, ReactNode } from 'react'
import { Link, type LinkProps } from 'react-router-dom'
import { Icon, type IconName } from './Icon'
import { Ring } from './Ring'

type Kind = 'primary' | 'secondary' | 'outline' | 'quiet' | 'danger'
type Size = 'md' | 'sm'

const classes = (kind: Kind, size: Size, extra?: string) =>
  ['c-btn', `c-btn-${kind}`, size === 'sm' && 'c-btn-sm', extra].filter(Boolean).join(' ')

/** The label slot: the idle and busy labels share one grid cell, so the width never changes. */
function Label({ busy, busyLabel, children }: { busy: boolean; busyLabel?: ReactNode; children: ReactNode }) {
  const swap = busyLabel != null
  return (
    <span className="c-btn-label">
      <span className="c-btn-idle" data-off={(busy && swap) || undefined} aria-hidden={(busy && swap) || undefined}>
        {children}
      </span>
      {swap && (
        <span className="c-btn-busy" data-off={!busy || undefined} aria-hidden={!busy || undefined}>
          {busyLabel}
        </span>
      )}
    </span>
  )
}

/**
 * Ka's button. When busy (loading rule L2) it is disabled with aria-busy, a 16px Ring takes the
 * icon's place (or an idle spacer's, with no icon) and the label says the verb (`busyLabel`), at the same width.
 */
export function Button({
  kind = 'secondary',
  size = 'md',
  icon,
  busy = false,
  busyLabel,
  type = 'button',
  className,
  disabled,
  children,
  ...rest
}: ComponentProps<'button'> & { // includes ref (onboarding measures the Send button)
  kind?: Kind
  size?: Size
  icon?: IconName
  busy?: boolean
  busyLabel?: string
}) {
  return (
    <button
      {...rest}
      type={type}
      className={classes(kind, size, className)}
      disabled={disabled || busy}
      aria-busy={busy || undefined}
    >
      {busy ? (
        <Ring size={16} />
      ) : icon ? (
        <Icon name={icon} size={16} />
      ) : (
        busyLabel != null && <span className="c-btn-lead" aria-hidden="true" /> // holds the Ring's place
      )}
      <Label busy={busy} busyLabel={busyLabel}>
        {children}
      </Label>
    </button>
  )
}

/** A link that looks like a Button. */
export function ButtonLink({
  kind = 'secondary',
  size = 'md',
  icon,
  className,
  children,
  ...rest
}: LinkProps & { kind?: Kind; size?: Size; icon?: IconName }) {
  return (
    <Link {...rest} className={classes(kind, size, className)}>
      {icon && <Icon name={icon} size={16} />}
      <span className="c-btn-label">{children}</span>
    </Link>
  )
}
