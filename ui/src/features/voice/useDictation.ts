import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import { ApiError, api } from '../../lib/api'
import { dictate, MAX_MS, type Dictation } from './dictation'
import { micError, startRecording, type Recording } from './recorder'

const REFUSED = new Set([400, 404, 413, 429, 503])
const UPLOAD_MS = 90_000 // a stalled connection in the car must end in a retry, not a stuck box
const RETRY = "Couldn't send the recording. Tap the mic to try again."

/** Tap to record, tap to stop; the transcript goes straight to `onText` (no review step). */
export function useDictation(
  onText: (text: string) => void,
  onNotice: (text: string) => void,
  wave = false, // flag voice_wave: read the mic level for the live wave
) {
  const [state, dispatch] = useReducer(dictate, { s: 'idle' } as Dictation)
  const [seconds, setSeconds] = useState(0)
  const rec = useRef<Recording | null>(null)
  const upload = useRef<AbortController | null>(null)
  const since = useRef(0)
  const live = useRef(state)
  const cb = useRef({ onText, onNotice })
  useEffect(() => {
    live.current = state
    cb.current = { onText, onNotice }
  })

  const stop = useCallback(async () => {
    const r = rec.current
    if (!r) return
    rec.current = null
    const blob = await r.stop()
    dispatch({ t: 'stopped', blob, ms: Date.now() - since.current })
  }, [])

  const discard = useCallback(() => {
    rec.current?.cancel()
    rec.current = null
    upload.current?.abort()
    dispatch({ t: 'reset' })
  }, [])

  const toggle = useCallback(() => {
    const d = live.current
    if (d.s === 'idle') {
      dispatch({ t: 'start' })
      // made here, inside the tap: iOS keeps an AudioContext made after an await silent
      let audio: AudioContext | undefined
      if (wave && typeof AudioContext !== 'undefined') {
        audio = new AudioContext()
        void audio.resume().catch(() => {})
      }
      startRecording(audio).then(
        (r) => {
          if (live.current.s !== 'starting') return r.cancel() // dropped while the mic opened
          rec.current = r
          since.current = Date.now()
          setSeconds(0)
          dispatch({ t: 'started', at: since.current })
        },
        (e) => {
          void audio?.close().catch(() => {})
          dispatch({ t: 'reset' })
          cb.current.onNotice(micError(e))
        },
      )
    } else if (d.s === 'starting') discard() // the mic is slow to open: the tap cancels it
    else if (d.s === 'recording') void stop()
    else if (d.s === 'failed') dispatch({ t: 'retry' })
  }, [stop, discard, wave])


  // Ticker and the two-minute cap.
  useEffect(() => {
    if (state.s !== 'recording') return
    const id = setInterval(() => {
      const ms = Date.now() - since.current
      setSeconds(Math.floor(ms / 1000))
      if (ms >= MAX_MS) void stop()
    }, 1000)
    return () => clearInterval(id)
  }, [state.s, stop])

  // Upload once per clip; a retry re-enters 'sending' with the same blob.
  const blob = state.s === 'sending' ? state.blob : null
  useEffect(() => {
    if (!blob) return
    const ctl = new AbortController()
    upload.current = ctl
    let timedOut = false
    const timer = setTimeout(() => {
      timedOut = true
      ctl.abort()
    }, UPLOAD_MS)
    api.transcribe(blob, ctl.signal).then(
      ({ text }) => {
        clearTimeout(timer)
        if (ctl.signal.aborted) return
        dispatch({ t: 'sent' })
        cb.current.onText(text)
      },
      (e) => {
        clearTimeout(timer)
        if (timedOut) return dispatch({ t: 'failed', message: RETRY })
        if (ctl.signal.aborted) return
        if (e instanceof ApiError && e.status === 422) {
          dispatch({ t: 'reset' })
          cb.current.onNotice("Didn't catch that.")
        } else if (e instanceof ApiError && REFUSED.has(e.status)) {
          dispatch({ t: 'reset' }) // the clip or the account was refused: a retry would fail again
          cb.current.onNotice(e.detail)
        } else dispatch({ t: 'failed', message: RETRY }) // lost connection or provider error
      },
    )
    return () => {
      clearTimeout(timer)
      ctl.abort()
    }
  }, [blob])

  // iOS suspends the mic when Ka leaves the screen; a half message is dropped, not sent.
  useEffect(() => {
    const hidden = () => {
      if (document.visibilityState !== 'hidden') return
      const s = live.current.s
      if (s !== 'starting' && s !== 'recording') return
      rec.current?.cancel()
      rec.current = null
      dispatch({ t: 'interrupted' })
      cb.current.onNotice('Recording stopped when Ka left the screen.')
    }
    document.addEventListener('visibilitychange', hidden)
    return () => document.removeEventListener('visibilitychange', hidden)
  }, [])

  useEffect(
    () => () => {
      rec.current?.cancel()
      upload.current?.abort()
    },
    [],
  )

  const level = useCallback(() => rec.current?.level() ?? 0, [])

  return { state, seconds, toggle, discard, level }
}
