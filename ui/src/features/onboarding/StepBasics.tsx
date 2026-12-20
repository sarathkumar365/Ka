import { Field, Input } from '../../core'
import { S } from '../../lib/strings'
import type { BasicsDraft } from './draft'

export function StepBasics({ value, onChange }: { value: BasicsDraft; onChange: (v: BasicsDraft) => void }) {
  const set = (k: keyof BasicsDraft) => (e: React.ChangeEvent<HTMLInputElement>) => onChange({ ...value, [k]: e.target.value })
  const T = S.onboarding.basics
  return (
    <div className="step">
      <h1>{T.title}</h1>
      <p className="lead">{T.lead}</p>
      <Field label={T.name}>
        <Input value={value.name} onChange={set('name')} />
      </Field>
      <Field label={T.where}>
        <Input value={value.where} onChange={set('where')} />
      </Field>
      <Field label={T.role}>
        <Input value={value.role} onChange={set('role')} />
      </Field>
    </div>
  )
}
