import { useEffect, useRef, useState, type ReactNode } from 'react'
import { GENERIC } from '../../lib/api'
import { copyText } from '../../lib/clipboard'
import { Icon } from '../../lib/icons'

// one row under a reply: copy, then the feedback buttons; .feedback supplies the look
export function ReplyActions({ text, children }: { text: string; children?: ReactNode }) {
  const [state, setState] = useState<'idle' | 'copied' | 'failed'>('idle')
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  useEffect(() => () => clearTimeout(timer.current), [])

  const copy = async () => {
    clearTimeout(timer.current)
    try {
      await copyText(text)
      setState('copied')
      timer.current = setTimeout(() => setState('idle'), 1500)
    } catch {
      setState('failed')
    }
  }
  return (
    <div className="feedback">
      <button type="button" aria-label={state === 'copied' ? 'Copied' : 'Copy reply'} onClick={copy}>
        <Icon name={state === 'copied' ? 'check' : 'copy'} size={16} />
      </button>
      {children}
      {state === 'failed' && <span role="alert">{GENERIC}</span>}
    </div>
  )
}
