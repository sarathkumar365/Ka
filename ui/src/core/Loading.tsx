import { useEffect, useState } from 'react'
import { S } from '../lib/strings'
import { Ring } from './Ring'

/** Loading rule L3: a centred Ring, shown only after `delayMs` so a fast load never flashes. */
export function Loading({ label, delayMs = 300 }: { label?: string; delayMs?: number }) {
  const [shown, setShown] = useState(false)
  useEffect(() => {
    const t = setTimeout(() => setShown(true), delayMs)
    return () => clearTimeout(t)
  }, [delayMs])
  if (!shown) return null
  return (
    <div className="c-loading" role="status" aria-label={label ?? S.loading}>
      <Ring size={36} />
    </div>
  )
}
