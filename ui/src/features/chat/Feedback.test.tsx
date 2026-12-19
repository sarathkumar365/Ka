import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, test, vi } from 'vitest'
import { Feedback } from './Feedback'

const sendFeedback = vi.fn()
vi.mock('../../lib/api', () => ({ sendFeedback: (...a: unknown[]) => sendFeedback(...a) }))

const view = () =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Feedback messageId={7} initial={{}} />
    </QueryClientProvider>,
  )

beforeEach(() => {
  sendFeedback.mockReset()
  sendFeedback.mockResolvedValue(undefined)
})

test('thumbs down saves at once; the note box opens only when asked', async () => {
  view()
  fireEvent.click(screen.getByLabelText('Bad reply'))
  await waitFor(() => expect(sendFeedback).toHaveBeenCalledWith(7, 'down'))
  expect(screen.queryByRole('textbox')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Add a note' }))
  fireEvent.change(screen.getByRole('textbox'), { target: { value: 'too long' } })
  fireEvent.click(screen.getByText('Send note'))
  await waitFor(() => expect(sendFeedback).toHaveBeenCalledWith(7, 'down', 'too long'))
})

test('thumbs up offers no note', async () => {
  view()
  fireEvent.click(screen.getByLabelText('Good reply'))
  await waitFor(() => expect(sendFeedback).toHaveBeenCalledWith(7, 'up'))
  expect(screen.queryByRole('button', { name: 'Add a note' })).toBeNull()
})

test('tapping the chosen rating again sends nothing; changing it drops the note', async () => {
  view()
  fireEvent.click(screen.getByLabelText('Bad reply'))
  await waitFor(() => expect(sendFeedback).toHaveBeenCalledTimes(1))
  fireEvent.click(screen.getByRole('button', { name: 'Add a note' }))
  fireEvent.change(screen.getByRole('textbox'), { target: { value: 'too long' } })
  fireEvent.click(screen.getByText('Send note'))
  await waitFor(() => expect(sendFeedback).toHaveBeenCalledTimes(2))
  await screen.findByRole('button', { name: 'Edit note' })
  fireEvent.click(screen.getByLabelText('Bad reply'))
  expect(sendFeedback).toHaveBeenCalledTimes(2)
  fireEvent.click(screen.getByLabelText('Good reply'))
  await waitFor(() => expect(sendFeedback).toHaveBeenCalledTimes(3))
  expect(screen.queryByRole('button', { name: 'Edit note' })).toBeNull()
  fireEvent.click(screen.getByLabelText('Bad reply'))
  await waitFor(() => expect(sendFeedback).toHaveBeenCalledTimes(4))
  expect(screen.getByRole('button', { name: 'Add a note' })).toBeTruthy()
})

test('rating buttons are icons with labels, not words', () => {
  view()
  const up = screen.getByRole('button', { name: 'Good reply' })
  expect(up.querySelector('svg')).not.toBeNull()
  expect(up.textContent).toBe('')
})

test('the note button is an icon with the same label', async () => {
  view()
  fireEvent.click(screen.getByLabelText('Bad reply'))
  const add = await screen.findByRole('button', { name: 'Add a note' })
  expect(add.querySelector('svg')).not.toBeNull()
  expect(add.textContent).toBe('')
})
