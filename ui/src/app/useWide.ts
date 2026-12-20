import { useEffect, useState } from 'react'

const QUERY = '(min-width: 900px)'

/** True from 900px up, where the sidebar is fixed; below that it is a drawer. Follows the window live. */
export function useWide(): boolean {
  const [wide, setWide] = useState(() => window.matchMedia(QUERY).matches)
  useEffect(() => {
    const mq = window.matchMedia(QUERY)
    const on = () => setWide(mq.matches)
    on()
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [])
  return wide
}
