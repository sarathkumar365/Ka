import { IconButton } from '../../core'
import { S } from '../../lib/strings'
import type { Dictation } from './dictation'

const LABEL: Record<Dictation['s'], string> = {
  idle: S.mic.idle,
  starting: S.mic.recording,
  recording: S.mic.recording,
  sending: S.mic.sending,
  failed: S.mic.failed,
}

export function MicButton({ state, disabled, onToggle }: { state: Dictation; disabled: boolean; onToggle: () => void }) {
  const on = state.s === 'starting' || state.s === 'recording'
  return (
    <IconButton
      className="mic"
      data-state={state.s}
      icon={on ? 'stop' : 'mic'}
      label={LABEL[state.s]}
      pressed={on}
      onClick={onToggle}
      disabled={disabled || state.s === 'sending'}
    />
  )
}
