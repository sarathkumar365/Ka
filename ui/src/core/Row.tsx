import type { ElementType, HTMLAttributes } from 'react'

/** One item of a list: a flat raised strip. Put a Tile, a `c-grow` body, then a Chip and buttons inside. */
export function Row({
  as: Tag = 'div',
  className,
  children,
  ...rest
}: HTMLAttributes<HTMLElement> & { as?: 'div' | 'li' }) {
  const El: ElementType = Tag
  return (
    <El {...rest} className={className ? `c-row ${className}` : 'c-row'}>
      {children}
    </El>
  )
}
