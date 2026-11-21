import { useEffect, useRef, useState } from 'react'
import { registerDraft, takeDraft } from '../auth/session'
import { Icon } from '../../lib/icons'
import type { Dictation } from '../voice/dictation'
import { MicButton } from '../voice/MicButton'

export function Composer({
  disabled,
  onSend,
  docked,
  placeholder,
  chrome,
  onFocusChange,
  voice,
}: {
  disabled: boolean
  onSend: (t: string) => void
  docked: boolean
  placeholder: string
  chrome: 'on' | 'dim' | 'off'
  /** focused, or still holding text after losing focus: the design's "typing" phase */
  onFocusChange: (typing: boolean) => void
  /** present only while flag voice is on: the mic takes the send button's place in an empty box */
  voice?: { state: Dictation; onToggle: () => void; onDiscard: () => void }
}) {
  const [text, setText] = useState('')
  useEffect(() => {
    const d = takeDraft() // a message left unsent when the session ended
    if (d) setText(d)
  }, [])
  const latest = useRef(text)
  useEffect(() => {
    latest.current = text
  }, [text])
  useEffect(() => {
    registerDraft(() => latest.current)
    return () => registerDraft(null)
  }, [])
  const submit = () => {
    const t = text.trim()
    if (!t || disabled) return
    setText('')
    onFocusChange(false)
    onSend(t)
  }
  const speaking = voice !== undefined && voice.state.s !== 'idle' && voice.state.s !== 'failed'
  const showMic = voice !== undefined && !text.trim()
  return (
    <div className="composer" data-docked={docked} data-chrome={chrome} data-busy={disabled}>
      <input
        type="text"
        aria-label="Message Ka"
        placeholder={placeholder}
        value={text}
        readOnly={speaking}
        enterKeyHint="send"
        onChange={(e) => {
          if (voice?.state.s === 'failed') voice.onDiscard() // typing instead drops the unsent clip
          setText(e.target.value)
        }}
        onFocus={() => onFocusChange(true)}
        onBlur={() => onFocusChange(text.trim() !== '')}
        onKeyDown={(e) => e.key === 'Enter' && !e.nativeEvent.isComposing && submit()}
      />
      {showMic ? (
        <MicButton state={voice.state} disabled={disabled} onToggle={voice.onToggle} />
      ) : (
        <button type="button" aria-label="Send" onClick={submit} disabled={disabled || !text.trim()}>
          <Icon name="send" />
        </button>
      )}
    </div>
  )
}
