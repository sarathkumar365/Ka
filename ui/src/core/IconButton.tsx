import type { ComponentProps } from 'react'
import { Icon, type IconName } from './Icon'

/** The small count on Pending. Always rendered so it can scale in and out. */
export function CountBadge({ count }: { count: number }) {
  return (
    <span className="c-badge" data-on={count > 0}>
      {count || ''}
    </span>
  )
}

/** A square icon-only button. `label` is its accessible name; `pressed` makes it a toggle. */
export function IconButton({
  icon,
  label,
  pressed,
  size = 'md',
  badge,
  type = 'button',
  className,
  ...rest
}: ComponentProps<'button'> & { // includes ref (a Menu trigger needs it)
  icon: IconName
  label: string
  pressed?: boolean
  size?: 'md' | 'sm'
  badge?: number
}) {
  return (
    <button
      {...rest}
      type={type}
      className={['c-iconbtn', size === 'sm' && 'c-iconbtn-sm', className].filter(Boolean).join(' ')}
      aria-label={label}
      aria-pressed={pressed}
    >
      <Icon name={icon} size={16} />
      {badge !== undefined && <CountBadge count={badge} />}
    </button>
  )
}
