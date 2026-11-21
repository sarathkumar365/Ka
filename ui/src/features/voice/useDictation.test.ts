import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const transcribe = vi.fn()
const startRecording = vi.fn()
vi.mock('../../lib/api', async (orig) => ({ ...(await orig<object>()), api: { transcribe: (...a: unknown[]) => transcribe(...a) } }))
vi.mock('./recorder', async (orig) => ({ ...(await orig<object>()), startRecording: () => startRecording() }))

import { useDictation } from './useDictation'

const blob = new Blob(['x'.repeat(2000)], { type: 'audio/mp4' })
const flush = () => act(async () => {})

beforeEach(() => vi.useFakeTimers())
afterEach(() => {
  vi.useRealTimers()
  vi.clearAllMocks()
})

describe('useDictation', () => {
  it('a stalled upload times out and keeps the clip for retry', async () => {
    startRecording.mockResolvedValue({ stop: async () => blob, cancel: () => {} })
    transcribe.mockImplementation(
      (_b: Blob, signal: AbortSignal) =>
        new Promise((_r, reject) => signal.addEventListener('abort', () => reject(new DOMException('x', 'AbortError')))),
    )
    const { result } = renderHook(() => useDictation(vi.fn(), vi.fn()))
    act(() => result.current.toggle())
    await flush()
    await act(async () => vi.advanceTimersByTime(1500))
    act(() => result.current.toggle())
    await flush()
    expect(result.current.state.s).toBe('sending')
    await act(async () => vi.advanceTimersByTime(91_000))
    expect(result.current.state).toMatchObject({ s: 'failed', blob })
  })

  it('a tap while the mic is still opening cancels instead of being ignored', async () => {
    let open: (r: unknown) => void = () => {}
    const cancel = vi.fn()
    startRecording.mockReturnValue(new Promise((r) => (open = r)))
    const { result } = renderHook(() => useDictation(vi.fn(), vi.fn()))
    act(() => result.current.toggle())
    await flush()
    expect(result.current.state.s).toBe('starting')
    act(() => result.current.toggle())
    expect(result.current.state.s).toBe('idle')
    await act(async () => open({ stop: async () => blob, cancel }))
    expect(cancel).toHaveBeenCalled() // the late mic is released, not left recording
    expect(result.current.state.s).toBe('idle')
  })
})
