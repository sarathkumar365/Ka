import type { ReactNode } from 'react'
import { GENERIC } from '../../lib/api'
import { IconButton } from '../../core'
import { S } from '../../lib/strings'
import { useCopy } from './useCopy'

// one row under a reply: copy, then the feedback buttons and the note form
export function ReplyActions({ text, children }: { text: string; children?: ReactNode }) {
  const { state, copy } = useCopy()
  return (
    <div className="reply-acts">
      <IconButton
        size="sm"
        icon={state === 'copied' ? 'check' : 'copy'}
        label={state === 'copied' ? S.copy.copied : S.copy.reply}
        onClick={() => copy(text)}
      />
      {children}
      {state === 'failed' && <span role="alert">{GENERIC}</span>}
    </div>
  )
}
