import { useQuery } from '@tanstack/react-query'
import { type MouseEvent, useEffect, useRef, useState } from 'react'
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { api, keys } from '../lib/api'
import { useFirstRunRedirect } from '../features/onboarding/gate'
import { Icon } from '../core/Icon'
import { CountBadge, IconButton } from '../core/IconButton'
import { Loading } from '../core/Loading'
import { S } from '../lib/strings'
import { Sidebar } from './Sidebar'
import { useNewChat } from './newChat'
import { useWide } from './useWide'
import { KaRingLayer } from '../features/onboarding/KaRing'

export function Shell() {
  // No focus refetch: an expired session is found by the next API call's 401, which saves the
  // place and the unsent message before going to login (see auth/session.ts).
  const { data: auth, isLoading } = useQuery({
    queryKey: keys.auth,
    queryFn: api.authStatus,
    retry: false,
    refetchOnWindowFocus: false,
  })
  if (isLoading || !auth) return <Loading />
  if (!auth.user) return <Navigate to="/welcome" replace />
  return <SignedIn username={auth.username} />
}

function SignedIn({ username }: { username: string | null }) {
  const [open, setOpen] = useState(false)
  const nav = useNavigate()
  const { pathname } = useLocation()
  const { data: pending = [] } = useQuery({ queryKey: keys.pending, queryFn: api.pending })
  useEffect(() => setOpen(false), [pathname])
  const { data: onboarding } = useQuery({
    queryKey: keys.onboarding,
    queryFn: api.onboardingStatus,
    retry: false,
    refetchOnWindowFocus: false,
  })
  useFirstRunRedirect(onboarding, pathname, nav)
  const count = pending.length
  // Pressing the icon of the screen you are on takes you back to chat, as in the design.
  const lastChat = useRef('/chat')
  useEffect(() => {
    if (pathname.startsWith('/chat')) lastChat.current = pathname
  }, [pathname])
  const backToChat = (path: string) => (e: MouseEvent) => {
    if (!pathname.startsWith(path) || e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return
    e.preventDefault()
    nav(lastChat.current)
  }
  const wide = useWide()
  // Crossing 900px starts the drawer closed, so going wide then narrow does not reopen it.
  const [prevWide, setPrevWide] = useState(wide)
  if (prevWide !== wide) {
    setPrevWide(wide)
    setOpen(false)
  }
  const menuButton = useRef<HTMLButtonElement>(null)
  const newChat = useNewChat()
  const wasOpen = useRef(false)
  useEffect(() => {
    // closing the drawer gives focus back to the menu button
    if (wasOpen.current && !open && !wide) menuButton.current?.focus()
    wasOpen.current = open
  }, [open, wide])
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [open])
  return (
    <KaRingLayer>
      <div className="app app-shell" data-wide={wide}>
        <Sidebar mode={wide ? 'fixed' : 'drawer'} open={open} onClose={() => setOpen(false)} pending={count} username={username} />
        <div className="c-pane" inert={!wide && open}>
          {!wide && (
            <header className="c-topbar">
              <div className="c-topbar-side">
                <IconButton ref={menuButton} icon="menu" label={S.nav.openMenu} onClick={() => setOpen(true)} />
                <Link to="/chat" className="c-wordmark">
                  {S.ka}
                </Link>
              </div>
              <div className="c-topbar-side">
                <IconButton icon="plus" label={S.nav.newChat} onClick={newChat} />
                <NavLink
                  to="/pending"
                  className="c-iconbtn"
                  data-pending-bell
                  aria-label={S.nav.pendingWaiting(count)}
                  onClick={backToChat('/pending')}
                >
                  <Icon name="inbox" size={16} />
                  <CountBadge count={count} />
                </NavLink>
              </div>
            </header>
          )}
          <main className="screen">
            <Outlet />
          </main>
        </div>
      </div>
    </KaRingLayer>
  )
}
