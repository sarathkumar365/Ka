import { useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Field, Input } from '../../core'
import { api, errorText, keys } from '../../lib/api'
import { S } from '../../lib/strings'
import { AuthFrame } from './AuthFrame'
import { setupProblem } from './rules'

/** Step 1 of onboarding: create an account, then the onboarding page takes over. */
export function SignupPage() {
  const { data: auth } = useQuery({ queryKey: keys.auth, queryFn: api.authStatus, retry: false })
  const rules = auth ?? { min_password: 10, username_rule: '^[a-z][a-z0-9_-]{2,31}$' }
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [again, setAgain] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const qc = useQueryClient()
  const nav = useNavigate()
  const edit = (set: (v: string) => void) => (e: React.ChangeEvent<HTMLInputElement>) => {
    set(e.target.value)
    setError(null)
  }
  const T = S.auth.signup
  const mismatch = again !== '' && !password.startsWith(again)
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const problem = setupProblem(rules, username, password, again)
    setError(problem)
    if (problem) return
    setBusy(true)
    try {
      await api.signup(username.trim(), password)
      qc.clear() // nothing cached from before this account may show
      nav('/onboarding', { replace: true })
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }
  return (
    <AuthFrame
      label={T.label}
      title={T.title}
      lead={T.lead}
      step={0}
      error={error}
      busy={busy}
      submit={T.submit}
      onSubmit={submit}
      switchTo={{ prompt: T.haveOne, label: T.signIn, to: '/login' }}
    >
      <Field label={S.auth.username} hint={T.usernameHint}>
        <Input
          autoComplete="username"
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          value={username}
          onChange={edit((v) => setUsername(v.toLowerCase()))}
        />
      </Field>
      <Field label={S.auth.password} hint={T.passwordHint(rules.min_password)}>
        <Input type="password" autoComplete="new-password" value={password} onChange={edit(setPassword)} />
      </Field>
      <Field label={S.auth.passwordAgain} hint={mismatch ? T.mismatch : undefined}>
        <Input type="password" autoComplete="new-password" value={again} onChange={edit(setAgain)} />
      </Field>
    </AuthFrame>
  )
}
