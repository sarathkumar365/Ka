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
  expect(result.current.text).toBe(text)
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

function frames() {
  let queue: FrameRequestCallback[] = []
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => queue.push(cb))
  vi.stubGlobal('cancelAnimationFrame', () => {})
  vi.spyOn(performance, 'now').mockReturnValue(0)
  let at = 0
  return (n = 1) => {
    for (let i = 0; i < n; i++) {
      const now = queue
      queue = []
      at += 1000
      act(() => now.forEach((cb) => cb(at)))
    }
  }
}

test('stays busy while the finished reply is still being paced in', () => {
  const flush = frames()
  const text = Array.from({ length: 60 }, (_, i) => `w${i}`).join(' ')
  const { result, rerender } = renderHook(({ t, a }) => usePacedText(t, a), { initialProps: { t: 'w0 w1 ', a: true } })
  rerender({ t: text, a: false }) // the answer arrived; nothing more shown yet
  expect(result.current.busy).toBe(true)
  flush(3)
  expect(result.current).toEqual({ text, busy: false })
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

test('a longer text after pacing stopped is shown, never left cut off', () => {
  const flush = frames()
  const { result, rerender } = renderHook(({ t, a }) => usePacedText(t, a), { initialProps: { t: '', a: true } })
  rerender({ t: 'short reply', a: false })
  flush(2) // caught up: the frame loop stops
  rerender({ t: 'short reply and then a much longer one', a: false })
  flush(2)
  expect(result.current.text).toBe('short reply and then a much longer one')
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})
