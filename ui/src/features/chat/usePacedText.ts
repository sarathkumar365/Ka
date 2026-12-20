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
export function usePacedText(text: string, arriving: boolean): string {
  const [paced] = useState(arriving) // this reply streamed in front of the reader
  const [n, setN] = useState(0)
  const live = useRef({ text, arriving, shown: 0 })
  useEffect(() => {
    live.current.text = text
    live.current.arriving = arriving
  }, [text, arriving])

  useEffect(() => {
    if (!paced || reduced()) return
    let raf = 0
    let last = performance.now()
    let budget = 0
    const tick = (now: number) => {
      const { text: full, arriving: open, shown } = live.current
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
            live.current.shown = next
            setN(next)
          }
        }
      } else if (!open) return // caught up with a finished reply: stop
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [paced])

  if (!paced || reduced()) return text
  return text.slice(0, Math.min(n, text.length))
}
