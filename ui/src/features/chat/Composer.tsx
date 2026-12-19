import { useEffect, useRef, useState } from 'react'
import { registerDraft, takeDraft } from '../auth/session'
import { Icon } from '../../lib/icons'
import type { Dictation } from '../voice/dictation'
import { MicButton } from '../voice/MicButton'
import { Wave } from '../voice/Wave'
import { ACCEPT, attachWhileDictating, filesFrom, pastedFile, type PendingAttachment } from './attachments'
import { PendingChips } from './AttachmentChips'
import { S } from '../../lib/strings'

export type ComposerAttach = {
  items: PendingAttachment[]
  onPick: (files: File[]) => void
  onRemove: (key: string) => void
  /** an upload is in flight or failed: send waits until it is done or removed */
  blocked: boolean
  /** uploaded and ready to send */
  ready: number
}

export function Composer({
  disabled,
  onSend,
  docked,
  placeholder,
  chrome,
  onFocusChange,
  voice,
  attach,
  fill,
  strip,
}: {
  disabled: boolean
  onSend: (t: string) => void
  docked: boolean
  placeholder: string
  chrome: 'on' | 'dim' | 'off'
  /** focused, or still holding text after losing focus: the design's "typing" phase */
  onFocusChange: (typing: boolean) => void
  /** present only when speech-to-text can run (`voice_ready`): the mic takes the send button's place in an empty box */
  voice?: { state: Dictation; onToggle: () => void; onDiscard: () => void; level?: () => number }
  /** paperclip, picker and chips */
  attach?: ComposerAttach
  /** words to put in the box (a dictated message that could not be sent, a message to edit); a new key refills */
  fill?: { text: string; key: number }
  /** a line above the box naming a mode the next send is in (editing a message), with its cancel */
  strip?: { label: string; onCancel: () => void }
}) {
  const [text, setText] = useState('')
  const [filled, setFilled] = useState<number>()
  if (fill && fill.key !== filled) {
    setFilled(fill.key) // set during render, not in an effect: no extra paint with the old text
    setText(fill.text)
  }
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
  const picker = useRef<HTMLInputElement>(null)
  const ready = attach?.ready ?? 0
  const blocked = attach?.blocked ?? false
  const canSend = (text.trim() !== '' || ready > 0) && !blocked
  const submit = () => {
    const t = text.trim()
    if (!canSend || disabled) return
    setText('')
    onFocusChange(false)
    onSend(t)
  }
  const speaking = voice !== undefined && voice.state.s !== 'idle' && voice.state.s !== 'failed'
  const showMic = voice !== undefined && !text.trim() && ready === 0 && !attach?.items.length
  return (
    <div
      className="composer"
      data-docked={docked}
      data-chrome={chrome}
      data-busy={disabled}
      data-attach={attach !== undefined}
    >
      {strip && (
        <div className="edit-strip">
          <span>{strip.label}</span>
          <button type="button" aria-label={S.cancelEdit} onClick={strip.onCancel} disabled={disabled}>
            <Icon name="close" size={16} />
          </button>
        </div>
      )}
      {attach && <PendingChips items={attach.items} onRemove={attach.onRemove} />}
      {voice?.level && (voice.state.s === 'recording' || voice.state.s === 'sending') && (
        <Wave level={voice.level} frozen={voice.state.s !== 'recording'} />
      )}
      <input
        type="text"
        aria-label={S.messageKa}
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
        onPaste={(e) => {
          // a pasted screenshot attaches; a very long paste becomes a text file; other text goes into the box
          if (!attach || disabled || !attachWhileDictating(voice?.state.s)) return
          const picked = filesFrom(e.clipboardData)
          if (picked.length) {
            e.preventDefault()
            attach.onPick(picked)
            return
          }
          const long = pastedFile(e.clipboardData.getData('text'))
          if (!long) return
          e.preventDefault()
          attach.onPick([long])
        }}
      />
      {attach && (
        <>
          <input
            ref={picker}
            type="file"
            multiple
            accept={ACCEPT}
            hidden
            onChange={(e) => {
              attach.onPick(Array.from(e.target.files ?? []))
              e.target.value = '' // picking the same file again still fires
            }}
          />
          <button
            type="button"
            className="attach"
            aria-label={S.attach}
            disabled={disabled || speaking}
            onClick={() => picker.current?.click()}
          >
            <Icon name="paperclip" />
          </button>
        </>
      )}
      {showMic ? (
        <MicButton state={voice.state} disabled={disabled} onToggle={voice.onToggle} />
      ) : (
        <button type="button" aria-label={S.send} onClick={submit} disabled={disabled || !canSend}>
          <Icon name="send" />
        </button>
      )}
    </div>
  )
}
