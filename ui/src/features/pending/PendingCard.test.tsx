import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import type { ReactNode } from 'react'
import { beforeEach, expect, test, vi } from 'vitest'
import { api, type MemoryRow } from '../../lib/api'
import { MemoryCard } from './PendingPage'

vi.mock('../../lib/api', async (orig) => ({
  ...(await orig<typeof import('../../lib/api')>()),
  api: { approvePending: vi.fn(), rejectPending: vi.fn() },
}))
const approvePending = vi.mocked(api.approvePending)

const memoryRow: MemoryRow = {
  kind: 'memory',
  id: 7,
  type: 'fact',
  text: 'Prefers tea',
  old: null,
  source: null,
  created_at: '2026-12-19',
}
const renderCard = (ui: ReactNode) => render(<QueryClientProvider client={new QueryClient()}>{ui}</QueryClientProvider>)

beforeEach(() => vi.clearAllMocks())

test('deciding a card shows the busy verb on the pressed button and blocks both buttons', async () => {
  approvePending.mockReturnValue(new Promise(() => {})) // stays pending
  renderCard(<MemoryCard item={memoryRow} onDone={vi.fn()} />)
  fireEvent.click(screen.getByRole('button', { name: 'Approve' }))
  expect(await screen.findByRole('button', { name: /Approving/ })).toHaveProperty('disabled', true)
  expect(screen.getByRole('button', { name: 'Reject' })).toHaveProperty('disabled', true)
  expect(approvePending).toHaveBeenCalledTimes(1)
})
