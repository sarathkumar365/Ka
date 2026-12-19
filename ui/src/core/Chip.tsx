import type { ReactNode } from 'react'

/** A status pill, optionally with a dot. */
export function Chip({
  tone = 'grey',
  dot,
  children,
}: {
  tone?: 'grey' | 'lapis' | 'sage' | 'err'
  dot?: boolean
  children: ReactNode
}) {
  return (
    <span className={`c-chip c-chip-${tone}`}>
      {dot && <span className="c-chip-dot" />}
      {children}
    </span>
  )
}
