import { type FormEvent, useState } from 'react'
import { Button, Card, CardActions, Checkbox, Field, Input, Notice, Select, Textarea } from '../../core'
import { errorText } from '../../lib/api'
import { S } from '../../lib/strings'
import { type TriggerForm, triggerFromForm } from './loops'
import { useLoops } from './useLoops'

const DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']

export function NewTaskForm({ onDone }: { onDone: () => void }) {
  const { create } = useLoops()
  const T = S.loops.form
  const [name, setName] = useState('')
  const [brief, setBrief] = useState('')
  const [finance, setFinance] = useState(false)
  const [when, setWhen] = useState<TriggerForm>({ every: 'weekly', hours: 6, time: '08:00', day: 'mon' })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    create.mutate(
      { name: name.trim(), brief: brief.trim(), trigger: triggerFromForm(when), toolkits: finance ? ['finance'] : [] },
      { onSuccess: onDone },
    )
  }
  return (
    <Card as="form" className="task-form" onSubmit={submit} aria-label={T.label}>
      <div className="c-meta">{T.note}</div>
      <Field label={T.name}>
        <Input value={name} onChange={(e) => setName(e.target.value)} />
      </Field>
      <Field label={T.brief}>
        <Textarea value={brief} onChange={(e) => setBrief(e.target.value)} rows={3} />
      </Field>
      <Field label={T.when}>
        <Select value={when.every} onChange={(e) => setWhen({ ...when, every: e.target.value as TriggerForm['every'] })}>
          <option value="hours">{T.hours}</option>
          <option value="daily">{T.daily}</option>
          <option value="weekly">{T.weekly}</option>
        </Select>
      </Field>
      {when.every === 'hours' ? (
        <Field label={T.everyHours}>
          <Input type="number" min={1} value={when.hours} onChange={(e) => setWhen({ ...when, hours: Number(e.target.value) })} />
        </Field>
      ) : (
        <Field label={T.at}>
          <Input type="time" value={when.time} onChange={(e) => setWhen({ ...when, time: e.target.value })} />
        </Field>
      )}
      {when.every === 'weekly' && (
        <Field label={T.day}>
          <Select value={when.day} onChange={(e) => setWhen({ ...when, day: e.target.value })}>
            {DAYS.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </Select>
        </Field>
      )}
      <Checkbox checked={finance} onChange={setFinance} label={T.finance} />
      {create.error && <Notice tone="error">{errorText(create.error)}</Notice>}
      <CardActions>
        <Button kind="quiet" onClick={onDone}>
          {T.cancel}
        </Button>
        <Button
          kind="primary"
          type="submit"
          busy={create.isPending}
          busyLabel={T.save.busy}
          disabled={!name.trim() || brief.trim().length < 5}
        >
          {T.save.label}
        </Button>
      </CardActions>
    </Card>
  )
}
