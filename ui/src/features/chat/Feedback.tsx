import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { sendFeedback } from '../../lib/api'
import { Button, Card, CardActions, Field, IconButton, Textarea } from '../../core'
import { S } from '../../lib/strings'

type Rating = 'up' | 'down'
// renders inside ReplyActions' row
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
      <IconButton size="sm" icon="thumbsUp" label={S.feedback.good} pressed={rating === 'up'} onClick={() => rate('up')} />
      <IconButton size="sm" icon="thumbsDown" label={S.feedback.bad} pressed={rating === 'down'} onClick={() => rate('down')} />
      {rating === 'down' && !noting && (
        <IconButton
          size="sm"
          icon="note"
          label={noteSent ? S.feedback.editNote : S.feedback.addNote}
          onClick={() => setNoting(true)}
        />
      )}
      {rating === 'down' && noting && (
        // FeedbackNote: the note box opens under the row as its own card
        <Card
          as="form"
          className="feedback-note"
          onSubmit={(e) => {
            e.preventDefault()
            submitNote()
          }}
        >
          <Field label={S.feedback.note}>
            <Textarea rows={3} value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} />
          </Field>
          <CardActions>
            <Button kind="quiet" onClick={() => setNoting(false)}>
              {S.feedback.cancel}
            </Button>
            <Button
              kind="primary"
              type="submit"
              disabled={!note.trim()}
              busy={send.isPending}
              busyLabel={S.feedback.sending}
            >
              {S.feedback.sendNote}
            </Button>
          </CardActions>
        </Card>
      )}
      {send.isError && <span role="alert">{S.feedback.saveFailed}</span>}
    </>
  )
}
