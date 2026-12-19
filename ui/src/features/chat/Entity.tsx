import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { api, keys } from '../../lib/api'
import { type EntityMode, entityStyle } from './entityStyle'
import { S } from '../../lib/strings'

const BEAT_MS = 2400 // the design's breathing cycle
const LIGHTS = [0, 1, 2, 3, 4, 5]

/**
 * The Ka entity exactly as in the design prototype (Design/extracted/app.html): one element
 * whose position, size and corners change per phase, a faint copy that trails it, the wobbly
 * resting ring, and up to six lights for the cards waiting in Pending.
 */
/** `lights` fixes the Pending lights (the signed-out home screen has no Pending to ask about). */
export function Entity({ mode, lights }: { mode: EntityMode; lights?: number }) {
  const [beat, setBeat] = useState(0)
  const { data: pending = [] } = useQuery({
    queryKey: keys.pending,
    queryFn: api.pending,
    enabled: lights === undefined,
  })

  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const id = window.setInterval(() => setBeat((b) => b + 1), BEAT_MS)
    return () => window.clearInterval(id)
  }, [])
  const e = entityStyle(mode, beat)
  const box = { left: e.l, top: e.t, width: e.w, height: e.h, borderRadius: e.r }
  const lit = mode === 'empty' || mode === 'answering' || mode === 'waiting' || mode === 'docked'
  const count = lights ?? (lit ? pending.length : 0)
  return (
    <div className="entity-stage" data-mode={mode}>
      <div className="entity-trail" aria-hidden="true" style={{ ...box, transition: e.tr2 }} />
      <div
        className="entity"
        data-mode={mode}
        role="img"
        aria-label={S.ka}
        style={{
          ...box,
          borderWidth: e.bw,
          borderColor: e.bc,
          background: e.bg,
          boxShadow: e.sh,
          transform: e.tf,
          transition: e.tr,
        }}
      >
        {LIGHTS.map((i) => (
          <div key={i} className="entity-light" style={{ transform: `rotate(${28 + i * 60}deg)`, opacity: i < count ? 1 : 0 }}>
            <div />
          </div>
        ))}
      </div>
    </div>
  )
}
