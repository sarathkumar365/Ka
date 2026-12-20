import { act, renderHook } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { usePacedText } from './usePacedText'

test('slow frames still catch up within about a second', () => {
  let queue: FrameRequestCallback[] = []
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => queue.push(cb))
  vi.stubGlobal('cancelAnimationFrame', () => {})
  vi.spyOn(performance, 'now').mockReturnValue(0)
  const text = Array.from({ length: 60 }, (_, i) => `w${i}`).join(' ')
  const { result, rerender } = renderHook(({ t, a }) => usePacedText(t, a), { initialProps: { t: '', a: true } })
  rerender({ t: text, a: false }) // the whole reply arrived at once
  // a throttled pane: one frame a second
  for (const at of [1000, 2000]) {
    const now = queue
    queue = []
    act(() => now.forEach((cb) => cb(at)))
  }
  expect(result.current).toBe(text)
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})
