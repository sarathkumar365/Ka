import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router-dom'
import { afterEach, expect, test, vi } from 'vitest'
import { routes } from './routes'

const signedIn = { user: 'ana', username: 'ana', min_password: 10, username_rule: '^[a-z]+$', signup: true }
const bodies: Record<string, unknown> = {
  '/api/auth/status': signedIn,
  '/api/pending': [{ id: 'a' }, { id: 'b' }],
  '/api/conversations': [{ id: 'c1', title: 'Clocks', started_at: new Date().toISOString(), last_at: new Date().toISOString() }],
  '/api/onboarding/status': { needed: false },
  '/api/loops': [],
  '/api/conversations/c1': { id: 'c1', items: [], model: 'm', effort: null },
}

function renderSignedIn(path: string, { wide }: { wide: boolean }) {
  Element.prototype.scrollTo = () => {} // jsdom has none; the chat page scrolls to the newest message
  vi.stubGlobal('matchMedia', () => ({ matches: wide, addEventListener() {}, removeEventListener() {} }))
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) =>
      new Response(JSON.stringify(bodies[url] ?? []), { headers: { 'content-type': 'application/json' } }),
    ),
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return router
}

afterEach(() => vi.unstubAllGlobals())

test.each([[true], [false]])('one pending bell with its count (wide=%s)', async (wide) => {
  renderSignedIn('/chat', { wide })
  await waitFor(() => expect(document.querySelector('[data-pending-bell] .c-badge')?.textContent).toBe('2'))
  expect(document.querySelectorAll('[data-pending-bell]')).toHaveLength(1)
})

test('on a phone the sidebar opens from the menu button and closes after navigating', async () => {
  renderSignedIn('/chat', { wide: false })
  fireEvent.click(await screen.findByRole('button', { name: 'Open menu' }))
  expect(screen.getByRole('navigation', { name: 'Ka' }).closest('[data-open]')?.getAttribute('data-open')).toBe('true')
  fireEvent.click(screen.getByRole('link', { name: 'Loops' }))
  await waitFor(() => expect(document.querySelector('.c-sidebar')?.getAttribute('data-open')).toBe('false'))
})

test('Escape closes the drawer and focus returns to the menu button', async () => {
  renderSignedIn('/chat', { wide: false })
  const menu = await screen.findByRole('button', { name: 'Open menu' })
  fireEvent.click(menu)
  await waitFor(() => expect(document.activeElement?.closest('.c-sidebar')).not.toBeNull())
  fireEvent.keyDown(document, { key: 'Escape' })
  await waitFor(() => expect(document.querySelector('.c-sidebar')?.getAttribute('data-open')).toBe('false'))
  expect(document.activeElement).toBe(menu)
})

test('on a phone the top bar has New chat, which opens a fresh chat', async () => {
  const router = renderSignedIn('/chat/c1', { wide: false })
  const topbar = (await screen.findByRole('button', { name: 'Open menu' })).closest('header')!
  fireEvent.click(within(topbar).getByRole('button', { name: 'New chat' }))
  await waitFor(() => expect(router.state.location.pathname).toBe('/chat'))
})
