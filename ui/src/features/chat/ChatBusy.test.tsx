import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { expect, test, vi } from 'vitest'
import { ChatPage } from './ChatPage'

// The stream never sends a frame: the turn stays in `thinking` after the person's message.
vi.mock('../../lib/stream', () => ({ streamChat: () => new Promise(() => {}) }))
vi.mock('../../lib/api', async (actual) => {
  const real = await actual<typeof import('../../lib/api')>()
  return {
    ...real,
    api: {
      ...real.api,
      onboardingStatus: async () => ({ needed: false }),
      settings: async () => ({ voice_ready: false }),
      models: async () => ({ enabled: false, models: [], default: { model: '', effort: null } }),
      pending: async () => [],
    },
  }
})

async function startTurn(text: string) {
  vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener() {}, removeEventListener() {} }))
  Element.prototype.scrollTo = () => {} // jsdom does not scroll
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={['/chat']}>
        <Routes>
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/chat/:id" element={<ChatPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
  const box = screen.getByRole('textbox', { name: 'Message Ka' })
  fireEvent.change(box, { target: { value: text } })
  await act(async () => fireEvent.keyDown(box, { key: 'Enter' }))
  return view
}

test('while Ka works the ring is only in the activity row and the composer shows no status', async () => {
  const { container } = await startTurn('hello')
  const rings = container.querySelectorAll('.c-ring')
  expect(rings).toHaveLength(1)
  expect(rings[0].closest('.activity')).not.toBeNull()
  expect(screen.getByRole('textbox', { name: 'Message Ka' }).getAttribute('placeholder')).not.toMatch(/Thinking|Searching/)
  expect(container.querySelector('.chat')?.getAttribute('data-busy')).toBe('true')
  // one live region speaks the step, or screen readers hear it twice
  expect(screen.getAllByRole('status').map((r) => r.textContent)).toEqual(['Thinking'])
})
