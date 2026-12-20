import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { api } from '../../lib/api'
import { ActivityPage } from './ActivityPage'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

test('a failed fetch shows an error, not "Nothing yet."', async () => {
  vi.spyOn(api, 'activity').mockRejectedValue(new Error('boom'))
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <ActivityPage />
    </QueryClientProvider>,
  )
  await waitFor(() => expect(screen.getByRole('alert')).toBeTruthy())
  expect(screen.queryByText('Nothing yet.')).toBeNull()
})
