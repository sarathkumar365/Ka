import { useEffect, useRef, useState } from 'react'
import { copyText } from '../../lib/clipboard'

/** Copy with a short "Copied" state; shared by the reply copy and the code block copy. */
export function useCopy() {
  const [state, setState] = useState<'idle' | 'copied' | 'failed'>('idle')
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  useEffect(() => () => clearTimeout(timer.current), [])
  const copy = async (text: string) => {
    clearTimeout(timer.current)
    try {
      await copyText(text)
      setState('copied')
      timer.current = setTimeout(() => setState('idle'), 1500)
    } catch {
      setState('failed')
    }
  }
  return { state, copy }
}
