import { useEffect, useRef, useState } from 'react'

const MIN_WPS = 30 // words a second; faster when behind, so the text is never ~1 s behind the model
const reduced = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false

/** Index after `words` more whole words from `from`. While the reply arrives, a last word with
 *  nothing after it may still be growing, so it waits for the next piece. */
function advance(text: string, from: number, words: number, arriving: boolean): number {
  let i = from
  for (let w = 0; w < words && i < text.length; w++) {
    const start = i
    while (i < text.length && /\s/.test(text[i])) i++
    while (i < text.length && !/\s/.test(text[i])) i++
    if (i === text.length && arriving) return start
  }
  return i
}

const wordsIn = (s: string) => s.split(/\s+/).filter(Boolean).length

/**
 * The part of a streaming reply to show now: whole words, a few at a time on animation frames,
 * so a word never grows letter by letter or hops to the next line (KA-064). A reply that was
 * never streamed here (history, flag off) shows whole at once, as does any with reduced motion.
 */
export function usePacedText(text: string, arriving: boolean): { text: string; busy: boolean } {
  const [paced] = useState(arriving) // this reply streamed in front of the reader
  const [n, setN] = useState(0)
  const live = useRef({ text, arriving, shown: 0, raf: 0 })
  useEffect(() => {
    live.current.text = text
    live.current.arriving = arriving
  }, [text, arriving])

  // The frame loop stops once caught up with a finished reply; new text starts it again.
  useEffect(() => {
    const box = live.current
    if (!paced || reduced() || box.raf) return // a running loop reads the new text itself
    let last = performance.now()
    let budget = 0
    const tick = (now: number) => {
      const { text: full, arriving: open, shown } = box
      // no small cap: a throttled or hidden pane runs few frames, and must still catch up
      const dt = Math.max(0, (now - last) / 1000)
      last = now
      if (shown < full.length) {
        budget += Math.max(MIN_WPS, wordsIn(full.slice(shown))) * dt
        const words = Math.floor(budget)
        if (words >= 1) {
          budget -= words
          const next = advance(full, shown, words, open)
          if (next !== shown) {
            box.shown = next
            setN(next)
          }
        }
      } else if (!open) {
        box.raf = 0 // caught up with a finished reply: stop
        return
      }
      box.raf = requestAnimationFrame(tick)
    }
    box.raf = requestAnimationFrame(tick)
  }, [paced, text])
  // stop the loop only when the reply leaves the page
  useEffect(() => {
    const box = live.current
    return () => {
      cancelAnimationFrame(box.raf)
      box.raf = 0
    }
  }, [])

  if (!paced || reduced()) return { text, busy: arriving }
  const shown = text.slice(0, Math.min(n, text.length))
  return { text: shown, busy: arriving || shown.length < text.length }
}
