import { act, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { Loading } from './Loading'

afterEach(() => vi.useRealTimers())

test('the page loading ring waits 300 ms before it shows', () => {
  vi.useFakeTimers()
  render(<Loading />)
  expect(screen.queryByRole('status')).toBeNull()
  act(() => vi.advanceTimersByTime(300))
  expect(screen.getByRole('status', { name: 'Loading' })).toBeTruthy()
})
