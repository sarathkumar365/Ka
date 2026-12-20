import { Field, Input } from '../../core'
import type { BasicsDraft } from './draft'

export function StepBasics({ value, onChange }: { value: BasicsDraft; onChange: (v: BasicsDraft) => void }) {
  const set = (k: keyof BasicsDraft) => (e: React.ChangeEvent<HTMLInputElement>) => onChange({ ...value, [k]: e.target.value })
  return (
    <div className="step">
      <h1>First, the basics</h1>
      <p className="lead">Only what you want Ka to know. You can change any of it later.</p>
      <Field label="What should Ka call you?">
        <Input value={value.name} onChange={set('name')} />
      </Field>
      <Field label="Where do you live?">
        <Input value={value.where} onChange={set('where')} />
      </Field>
      <Field label="What do you do for work?">
        <Input value={value.role} onChange={set('role')} />
      </Field>
    </div>
  )
}
