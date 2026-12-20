import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import { Link, NavLink, useParams } from 'react-router-dom'
import { api, keys, type ConversationRow } from '../lib/api'
import { Button } from '../core/Button'
import { CountBadge } from '../core/IconButton'
import { Icon, type IconName } from '../core/Icon'
import { S } from '../lib/strings'
import { useNewChat } from './newChat'

const WEEK = 7 * 24 * 3600 * 1000

function groupConversations(rows: ConversationRow[], now: Date) {
  const recent = rows.filter((r) => now.getTime() - new Date(r.last_at).getTime() < WEEK)
  const older = rows.filter((r) => !recent.includes(r))
  return [
    { label: S.nav.thisWeek, rows: recent },
    { label: S.nav.earlier, rows: older },
  ].filter((g) => g.rows.length)
}

/** One destination in the Sidebar. `bell` marks the Pending item the onboarding ring flies to. */
export function NavItem({
  to,
  icon,
  label,
  count,
  bell,
}: {
  to: string
  icon: IconName
  label: string
  count?: number
  bell?: boolean
}) {
  return (
    <NavLink to={to} className="c-nav" data-pending-bell={bell || undefined}>
      <Icon name={icon} size={16} />
      <span className="c-ell">{label}</span>
      {count !== undefined && <CountBadge count={count} />}
    </NavLink>
  )
}

/**
 * Ka's left navigation. Fixed beside the page from 900px up; below that a drawer opened from the
 * top bar (`open`), with a scrim that closes it.
 */
export function Sidebar({
  mode,
  open,
  onClose,
  pending,
  username,
}: {
  mode: 'fixed' | 'drawer'
  open: boolean
  onClose: () => void
  pending: number
  username: string | null
}) {
  const newChat = useNewChat()
  const { id } = useParams()
  const { data = [] } = useQuery({ queryKey: keys.conversations, queryFn: api.conversations })
  const shown = mode === 'fixed' || open
  const side = useRef<HTMLElement>(null)
  useEffect(() => {
    if (mode === 'drawer' && open) side.current?.querySelector<HTMLElement>('a, button')?.focus()
  }, [mode, open])
  return (
    <>
      {mode === 'drawer' && <button className="c-scrim" data-open={open} aria-label={S.nav.close} tabIndex={-1} onClick={onClose} />}
      <aside className="c-sidebar" ref={side} data-mode={mode} data-open={shown} aria-hidden={!shown} inert={!shown}>
        <nav aria-label={S.ka}>
          <div className="c-side-head">
            <Link to="/chat" className="c-wordmark">
              {S.ka}
            </Link>
          </div>
          <Button icon="plus" className="c-side-new" onClick={newChat}>
            {S.nav.newChat}
          </Button>
          <div className="c-side-gap" />
          <NavItem to="/pending" icon="inbox" label={S.nav.pending} count={pending} bell={mode === 'fixed'} />
          <NavItem to="/loops" icon="loop" label={S.nav.loops} />
          <NavItem to="/activity" icon="list" label={S.nav.activity} />
          <div className="c-side-list">
            {groupConversations(data, new Date()).flatMap((g) => [
              <div key={g.label} className="c-side-group">
                {g.label}
              </div>,
              ...g.rows.map((c) => (
                <Link key={c.id} to={`/chat/${c.id}`} className="c-nav" aria-current={c.id === id ? 'page' : undefined}>
                  <span className="c-ell">{c.title}</span>
                </Link>
              )),
            ])}
          </div>
          <NavLink to="/settings" className="c-nav c-side-foot">
            <Icon name="settings" size={16} />
            <span className="c-ell">{S.nav.settings}</span>
            {username && <span className="c-meta">{username}</span>}
          </NavLink>
        </nav>
      </aside>
    </>
  )
}
