import { useEffect, useRef } from 'react'
import { ringPath } from './ringPath'

/**
 * Ka's one loading mark, from the design's "Ka entity" board: a small ring that breathes (radius 9
 * ±1.5 px) and wobbles (three sine lobes drifting at different speeds), with a bright arc, 28% of
 * the outline, drifting round it at 0.45 turns a second. Held still under reduced motion.
 * Used for L1 (chat ActivityRow, 28px), L2 (busy Button, 16px) and L3/L4 (page and job loading).
 */
export function Ring({ size = 16 }: { size?: number }) {
  const ring = useRef<SVGPathElement>(null)
  const arc = useRef<SVGPathElement>(null)
  useEffect(() => {
    const still = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false // jsdom has no matchMedia
    const t0 = performance.now()
    let raf = 0
    const frame = (now: number) => {
      const p = ringPath((now - t0) / 1000, still)
      ring.current?.setAttribute('d', p.ring)
      arc.current?.setAttribute('d', p.arc)
      if (!still) raf = requestAnimationFrame(frame)
    }
    raf = requestAnimationFrame(frame)
    return () => cancelAnimationFrame(raf)
  }, [])
  return (
    <svg className="c-ring" width={size} height={size} viewBox="-20 -20 40 40" aria-hidden="true">
      <path ref={ring} className="c-ring-edge" />
      <path ref={arc} className="c-ring-arc" />
    </svg>
  )
}
