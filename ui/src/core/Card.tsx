import type { ElementType, HTMLAttributes, ReactNode } from 'react'
import { Icon, type IconName } from './Icon'

type Tone = 'lapis' | 'sage' | 'grey'

const join = (...c: (string | false | undefined)[]) => c.filter(Boolean).join(' ')

/** The raised container: gradient, soft shadow, no border. Add `c-card-list` for rows that run edge to edge. */
export function Card({
  as: Tag = 'div',
  className,
  children,
  ...rest
}: HTMLAttributes<HTMLElement> & { as?: 'div' | 'section' | 'form' }) {
  const El: ElementType = Tag
  return (
    <El {...rest} className={join('c-card', className)}>
      {children}
    </El>
  )
}

/** A small rounded square holding one icon; the colour says what kind of thing it is. */
export function Tile({ icon, tone = 'lapis', size = 'md' }: { icon: IconName; tone?: Tone; size?: 'md' | 'sm' }) {
  return (
    <span className={join('c-tile', `c-tile-${tone}`, size === 'sm' && 'c-tile-sm')}>
      <Icon name={icon} size={16} />
    </span>
  )
}

/** The top of a card: Tile, title, a meta line, and something on the right. */
export function CardHead({
  icon,
  tone,
  title,
  meta,
  aside,
}: {
  icon: IconName
  tone?: Tone
  title: ReactNode
  meta?: ReactNode
  aside?: ReactNode
}) {
  return (
    <div className="c-cardhead">
      <Tile icon={icon} tone={tone} />
      <div className="c-grow">
        <div className="c-cardhead-title">{title}</div>
        {meta && <div className="c-meta">{meta}</div>}
      </div>
      {aside && <div className="c-meta">{aside}</div>}
    </div>
  )
}

/** The buttons at the foot of a card: right-aligned, wrapping on a narrow screen. */
export function CardActions({ children }: { children: ReactNode }) {
  return <div className="c-acts">{children}</div>
}

/** Small labelled figures on a recessed strip: Now/After, Rows/Money in. */
export function Stats({ items }: { items: { label: string; value: ReactNode }[] }) {
  return (
    <dl className="c-stats">
      {items.map((it) => (
        <div key={it.label}>
          <dt>{it.label}</dt>
          <dd>{it.value}</dd>
        </div>
      ))}
    </dl>
  )
}

/** Nothing to show: a Tile, a title and a line. Focusable by script (Pending moves focus here). */
export function EmptyState({
  icon,
  title,
  body,
  tone = 'sage',
}: {
  icon: IconName
  title: string
  body?: string
  tone?: 'sage' | 'grey'
}) {
  return (
    <div className="c-card c-empty" tabIndex={-1}>
      <Tile icon={icon} tone={tone} />
      <div className="c-empty-title">{title}</div>
      {body && <div className="c-empty-body">{body}</div>}
    </div>
  )
}
