import type { ReactNode } from 'react'
import { Markdown } from './Markdown'
import { usePacedText } from './usePacedText'

/** A reply: paced word by word while it streams; `aria-busy` until the last word is shown (no live
 *  region on growing text: the status line says once that Ka replied). Pacing runs behind the model,
 *  so the reply counts as arriving until it catches up, not only until the answer event. `actions`
 *  (copy, feedback) show only then too, so they never copy unseen text or slide down as words land. */
export function Answer({ text, arriving, actions }: { text: string; arriving: boolean; actions?: ReactNode }) {
  const paced = usePacedText(text, arriving)
  return (
    <>
      <div aria-busy={paced.busy}>
        <Markdown text={paced.text} arriving={paced.busy} />
      </div>
      {!paced.busy && actions}
    </>
  )
}
