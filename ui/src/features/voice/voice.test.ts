import { describe, expect, it } from 'vitest'
import { dictate, MIN_MS, type Dictation } from './dictation'
import { pickMime } from './recorder'

const blob = new Blob(['x'], { type: 'audio/mp4' })

describe('pickMime', () => {
  it('prefers mp4 (iOS), then opus webm', () => {
    expect(pickMime(() => true)).toBe('audio/mp4')
    expect(pickMime((t) => t.startsWith('audio/webm'))).toBe('audio/webm;codecs=opus')
    expect(pickMime(() => false)).toBeUndefined()
  })
})

describe('dictate', () => {
  const rec: Dictation = { s: 'recording', since: 0 }
  it('drops clips under a second instead of sending them', () => {
    expect(dictate(rec, { t: 'stopped', blob, ms: MIN_MS - 1 })).toEqual({ s: 'idle' })
    expect(dictate(rec, { t: 'stopped', blob, ms: MIN_MS })).toEqual({ s: 'sending', blob })
  })
  it('keeps the clip after a failed upload and retries the same clip', () => {
    const failed = dictate({ s: 'sending', blob }, { t: 'failed', message: 'offline' })
    expect(failed).toEqual({ s: 'failed', blob, message: 'offline' })
    expect(dictate(failed, { t: 'retry' })).toEqual({ s: 'sending', blob })
  })
  it('drops the recording when Ka leaves the screen, and reset clears any state', () => {
    expect(dictate(rec, { t: 'interrupted' })).toEqual({ s: 'idle' })
    expect(dictate({ s: 'sending', blob }, { t: 'reset' })).toEqual({ s: 'idle' })
  })
})
