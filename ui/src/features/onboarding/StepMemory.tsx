import { Button, Field, Select, Textarea } from '../../core'
import { S } from '../../lib/strings'
import { ASSISTANTS, MAX_SOURCES, type MemoryEntry, nextAssistant } from './memory'

const PROMPT =
  'List everything you have remembered about me: facts about my life and work, my preferences, and any rules I asked you to follow. One item per line. Do not guess; include only what you actually know.'

export function StepMemory({ entries, onChange }: { entries: MemoryEntry[]; onChange: (e: MemoryEntry[]) => void }) {
  const T = S.onboarding
  const update = (id: number, patch: Partial<MemoryEntry>) =>
    onChange(entries.map((e) => (e.id === id ? { ...e, ...patch } : e)))
  const add = () =>
    onChange([...entries, { id: Math.max(0, ...entries.map((e) => e.id)) + 1, source: nextAssistant(entries), text: '' }])
  return (
    <div className="step">
      <h1>Bring memory from other assistants</h1>
      <p className="lead">
        Ask each assistant you use to export what it remembers about you, then paste each answer in its own box.
      </p>
      <div className="sub">
        Ask it: <em>{PROMPT}</em>
      </div>
      <div>
        <Button size="sm" icon="copy" onClick={() => navigator.clipboard?.writeText(PROMPT)}>
          {T.copyQuestion}
        </Button>
      </div>
      {entries.map((e) => (
        <div key={e.id} className="obmem">
          <div className="obmem-head">
            <div className="c-grow">
              <Field label="Assistant">
                <Select value={e.source} onChange={(ev) => update(e.id, { source: ev.target.value })}>
                  {ASSISTANTS.map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </Select>
              </Field>
            </div>
            {entries.length > 1 && (
              <Button kind="quiet" onClick={() => onChange(entries.filter((x) => x.id !== e.id))}>
                {T.remove}
              </Button>
            )}
          </div>
          <Field label={`Pasted memory export from ${e.source}`}>
            <Textarea rows={7} value={e.text} maxLength={60000} onChange={(ev) => update(e.id, { text: ev.target.value })} />
          </Field>
        </div>
      ))}
      {entries.length < MAX_SOURCES && (
        <div>
          <Button icon="plus" onClick={add}>
            {T.addAssistant}
          </Button>
        </div>
      )}
      <div className="sub">Nothing is sent yet. The same fact from two assistants is kept once.</div>
    </div>
  )
}
