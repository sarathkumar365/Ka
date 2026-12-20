import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Icon } from './Icon'

/** The top of a page: title, one line under it, and the main action on the right. */
export function PageHeader({ title, sub, action }: { title: string; sub?: ReactNode; action?: ReactNode }) {
  return (
    <header className="c-pagehead">
      <div className="c-grow">
        <h1 className="c-pagehead-title">{title}</h1>
        {sub && <div className="c-pagehead-sub">{sub}</div>}
      </div>
      {action}
    </header>
  )
}

/** A titled group on a page. */
export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="c-section">
      <h2 className="c-section-title">{title}</h2>
      {children}
    </section>
  )
}

/** A line inside a list Card: optional lead (a small Tile), title, detail, then a control. With `to` the whole line is a link. */
export function SettingRow({
  title,
  detail,
  action,
  to,
  lead,
}: {
  title: ReactNode
  detail?: ReactNode
  action?: ReactNode
  to?: string
  lead?: ReactNode
}) {
  const body = (
    <>
      {lead}
      <div className="c-grow">
        <div className="c-setrow-title">{title}</div>
        {detail && <div className="c-meta">{detail}</div>}
      </div>
      {action}
      {to && <Icon name="chevron" size={16} />}
    </>
  )
  return to ? (
    <Link to={to} className="c-setrow c-setrow-link">
      {body}
    </Link>
  ) : (
    <div className="c-setrow">{body}</div>
  )
}
