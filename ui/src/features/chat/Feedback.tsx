import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { sendFeedback } from '../../lib/api'
import { Icon } from '../../lib/icons'
import { S } from '../../lib/strings'

type Rating = 'up' | 'down'
// renders inside ReplyActions' .feedback row
type Props = { messageId: number; initial: { rating?: Rating; note?: string | null } }

export function Feedback({ messageId, initial }: Props) {
  const [rating, setRating] = useState<Rating | undefined>(initial.rating)
  const [noting, setNoting] = useState(false)
  const [note, setNote] = useState(initial.note ?? '')
  const [noteSent, setNoteSent] = useState(Boolean(initial.note))
  const send = useMutation({
    mutationFn: (v: { rating: Rating; note?: string }) => v.note === undefined ? sendFeedback(messageId, v.rating) : sendFeedback(messageId, v.rating, v.note),
  })

  const rate = async (r: Rating) => {
    if (r === rating) return // the server would drop the saved note for a repeat tap
    const before = rating
    const prev = { note, noteSent }
    setRating(r) // shown at once; put back if the save fails
    setNoting(false)
    setNote('') // a new rating replaces the saved note on the server
    setNoteSent(false)
    try {
      await send.mutateAsync({ rating: r })
    } catch {
      setRating(before)
      setNote(prev.note)
      setNoteSent(prev.noteSent)
    }
  }
  const submitNote = async () => {
    const text = note.trim()
    if (!text) return
    try {
      await send.mutateAsync({ rating: 'down', note: text })
      setNoteSent(true)
      setNoting(false)
    } catch {
      /* the alert below says it failed; the box stays open */
    }
  }

  return (
    <>
      <button type="button" aria-label={S.feedback.good} aria-pressed={rating === 'up'} onClick={() => rate('up')}>
        <Icon name="thumbsUp" size={16} />
      </button>
      <button type="button" aria-label={S.feedback.bad} aria-pressed={rating === 'down'} onClick={() => rate('down')}>
        <Icon name="thumbsDown" size={16} />
      </button>
      {rating === 'down' && !noting && (
        <button type="button" aria-label={noteSent ? S.feedback.editNote : S.feedback.addNote} onClick={() => setNoting(true)}>
          <Icon name="note" size={16} />
        </button>
      )}
      {rating === 'down' && noting && (
        <form
          onSubmit={(e) => {
            e.preventDefault()
            submitNote()
          }}
        >
          <textarea
            aria-label={S.feedback.note}
            value={note}
            maxLength={500}
            onChange={(e) => setNote(e.target.value)}
          />
          <button type="submit" disabled={send.isPending || !note.trim()}>
            {S.feedback.sendNote}
          </button>
        </form>
      )}
      {send.isError && <span role="alert">{S.feedback.saveFailed}</span>}
    </>
  )
}
