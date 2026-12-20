import { Button, Field, Select, Textarea } from '../../core'
import { S } from '../../lib/strings'
import { ASSISTANTS, MAX_SOURCES, type MemoryEntry, nextAssistant } from './memory'

export function StepMemory({ entries, onChange }: { entries: MemoryEntry[]; onChange: (e: MemoryEntry[]) => void }) {
  const T = S.onboarding
  const M = T.memory
  const PROMPT = M.prompt
  const update = (id: number, patch: Partial<MemoryEntry>) =>
    onChange(entries.map((e) => (e.id === id ? { ...e, ...patch } : e)))
  const add = () =>
    onChange([...entries, { id: Math.max(0, ...entries.map((e) => e.id)) + 1, source: nextAssistant(entries), text: '' }])
  return (
    <div className="step">
      <h1>{M.title}</h1>
      <p className="lead">{M.lead}</p>
      <div className="sub">
        {M.ask} <em>{PROMPT}</em>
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
              <Field label={M.assistant}>
                <Select value={e.source} onChange={(ev) => update(e.id, { source: ev.target.value })}>
                  {ASSISTANTS.map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </Select>
              </Field>
            </div>
            {entries.length > 1 && (
              <Button kind="quiet" aria-label={S.remove(e.source)} onClick={() => onChange(entries.filter((x) => x.id !== e.id))}>
                {T.remove}
              </Button>
            )}
          </div>
          <Field label={M.pasted(e.source)}>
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
      <div className="sub">{M.note}</div>
    </div>
  )
}
