import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { api, type LoopTask } from '../../lib/api'
import { TaskRow } from './TaskRow'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

const task = (over: Partial<LoopTask>): LoopTask =>
  ({
    id: 'T-1', name: 'n', kind: 'agent', builtin: null, brief: 'b', toolkits: [], mode: 'shadow',
    status: 'active', created_by: 'ui', created_at: '2031-04-05T08:00:00', last_checkin: null,
    last_run: null, approved: 0, rejected: 0, trigger: { type: 'interval', minutes: 60 }, ...over,
  }) as LoopTask

const renderRow = (t: LoopTask) =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <TaskRow t={t} now={new Date('2031-04-05T10:00:00')} />
    </QueryClientProvider>,
  )

test('a built-in task has no Delete in its menu; a made task does', () => {
  renderRow(task({ name: 'Statement import', kind: 'builtin' }))
  fireEvent.click(screen.getByRole('button', { name: 'Statement import actions' }))
  expect(screen.queryByRole('menuitem', { name: 'Delete' })).toBeNull()
  cleanup()
  renderRow(task({ name: 'Job digest' }))
  fireEvent.click(screen.getByRole('button', { name: 'Job digest actions' }))
  expect(screen.getByRole('menuitem', { name: 'Delete' })).toBeTruthy()
})

test('Hide runs closes the panel even while an error shows', async () => {
  vi.spyOn(api, 'updateLoop').mockRejectedValue(new Error('boom'))
  renderRow(task({ name: 'Job digest' }))
  fireEvent.click(screen.getByRole('button', { name: 'Job digest actions' }))
  fireEvent.click(screen.getByRole('menuitem', { name: 'Pause' }))
  await waitFor(() => expect(screen.getByRole('alert')).toBeTruthy())
  fireEvent.click(screen.getByRole('button', { name: 'Job digest actions' }))
  fireEvent.click(screen.getByRole('menuitem', { name: 'Hide runs' }))
  await waitFor(() => expect(screen.queryByRole('alert')).toBeNull())
})

test('an older failure is dropped once a newer action succeeds', async () => {
  vi.spyOn(api, 'updateLoop').mockRejectedValue(new Error('boom'))
  vi.spyOn(api, 'runLoop').mockResolvedValue({ started: true })
  renderRow(task({ name: 'Job digest' }))
  fireEvent.click(screen.getByRole('button', { name: 'Job digest actions' }))
  fireEvent.click(screen.getByRole('menuitem', { name: 'Pause' }))
  await waitFor(() => expect(screen.getByRole('alert')).toBeTruthy())
  fireEvent.click(screen.getByRole('button', { name: 'Run' }))
  await waitFor(() => expect(screen.queryByRole('alert')).toBeNull())
})
