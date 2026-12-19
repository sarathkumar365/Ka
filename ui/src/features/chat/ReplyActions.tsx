import type { ReactNode } from 'react'
import { GENERIC } from '../../lib/api'
import { Icon } from '../../lib/icons'
import { S } from '../../lib/strings'
import { useCopy } from './useCopy'

// one row under a reply: copy, then the feedback buttons; .feedback supplies the look
export function ReplyActions({ text, children }: { text: string; children?: ReactNode }) {
  const { state, copy } = useCopy()
  return (
    <div className="feedback">
      <button type="button" aria-label={state === 'copied' ? S.copy.copied : S.copy.reply} onClick={() => copy(text)}>
        <Icon name={state === 'copied' ? 'check' : 'copy'} size={16} />
      </button>
      {children}
      {state === 'failed' && <span role="alert">{GENERIC}</span>}
    </div>
  )
}
