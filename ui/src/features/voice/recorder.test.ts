import { afterEach, expect, it, vi } from 'vitest'
import { startRecording } from './recorder'

class StuckRecorder {
  static isTypeSupported = (t: string) => t === 'audio/mp4'
  state = 'inactive'
  mimeType = 'audio/mp4'
  ondataavailable: ((e: { data: Blob }) => void) | null = null
  onstop: (() => void) | null = null
  start() {
    this.state = 'recording'
    this.ondataavailable?.({ data: new Blob(['abc'], { type: 'audio/mp4' }) })
  }
  stop() {} // iOS after an audio interruption: onstop never fires
}

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

it('stop resolves with the collected audio even when the recorder never reports stopping', async () => {
  vi.useFakeTimers()
  const track = { stop: vi.fn() }
  vi.stubGlobal('MediaRecorder', StuckRecorder)
  Object.defineProperty(navigator, 'mediaDevices', {
    configurable: true,
    value: { getUserMedia: async () => ({ getTracks: () => [track] }) },
  })
  const rec = await startRecording()
  const done = rec.stop()
  await vi.advanceTimersByTimeAsync(3500)
  const blob = await done
  expect(blob.size).toBe(3)
  expect(track.stop).toHaveBeenCalled()
})
