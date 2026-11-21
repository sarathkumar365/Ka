import { Icon } from '../../lib/icons'
import type { Dictation } from './dictation'

const LABEL: Record<Dictation['s'], string> = {
  idle: 'Speak a message',
  starting: 'Stop and send',
  recording: 'Stop and send',
  sending: 'Sending your message',
  failed: 'Try sending again',
}

export function MicButton({ state, disabled, onToggle }: { state: Dictation; disabled: boolean; onToggle: () => void }) {
  const on = state.s === 'starting' || state.s === 'recording'
  return (
    <button
      type="button"
      className="mic"
      data-state={state.s}
      aria-label={LABEL[state.s]}
      aria-pressed={on}
      onClick={onToggle}
      disabled={disabled || state.s === 'sending'}
    >
      <Icon name={on ? 'stop' : 'mic'} />
    </button>
  )
}
