import { useEffect, useRef } from 'react'
import { barHeight } from './wave'

const STEP_MS = 50 // one new bar every 50 ms
const BAR = 3 // px wide
const GAP = 2

/** Live wave while dictating (flag voice_wave): newest bar on the right, tall while speaking,
 *  dots in a pause. Drawn on a canvas in requestAnimationFrame, so no React render per bar.
 *  `frozen` (the clip is uploading) keeps the last picture. */
export function Wave({ level, frozen }: { level: () => number; frozen: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const bars = useRef<number[]>([])
  useEffect(() => {
    const el = canvas.current
    const g = el?.getContext('2d')
    if (!el || !g || frozen) return
    let raf = 0
    let last = 0
    const frame = (t: number) => {
      raf = requestAnimationFrame(frame)
      if (t - last < STEP_MS) return
      last = t
      const dpr = window.devicePixelRatio || 1
      const w = el.clientWidth
      const h = el.clientHeight
      if (el.width !== Math.round(w * dpr)) {
        el.width = Math.round(w * dpr)
        el.height = Math.round(h * dpr)
      }
      const fit = Math.max(1, Math.floor(w / (BAR + GAP)))
      bars.current.push(barHeight(level()))
      if (bars.current.length > fit) bars.current.splice(0, bars.current.length - fit)
      g.setTransform(dpr, 0, 0, dpr, 0, 0)
      g.clearRect(0, 0, w, h)
      g.fillStyle = getComputedStyle(el).color
      bars.current.forEach((v, i) => {
        const x = w - (bars.current.length - i) * (BAR + GAP)
        const bh = Math.max(BAR, v * h)
        g.beginPath()
        g.roundRect(x, (h - bh) / 2, BAR, bh, BAR / 2)
        g.fill()
      })
    }
    raf = requestAnimationFrame(frame)
    return () => cancelAnimationFrame(raf)
  }, [level, frozen])
  return <canvas ref={canvas} className="wave" aria-hidden="true" />
}
