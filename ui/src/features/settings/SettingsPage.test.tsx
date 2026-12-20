import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, test, vi } from 'vitest'
import { api } from '../../lib/api'
import { SettingsPage } from './SettingsPage'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

test('a failed sign-out says so and the button comes back', async () => {
  vi.spyOn(api, 'logout').mockRejectedValue(new Error('boom'))
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter>
        <SettingsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  fireEvent.click(screen.getByRole('button', { name: 'Sign out' }))
  await waitFor(() => expect(screen.getByRole('alert')).toBeTruthy())
  expect(screen.getByRole('button', { name: 'Sign out' })).toBeTruthy()
})
