import { useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Field, Input } from '../../core'
import { api, errorText, keys } from '../../lib/api'
import { S } from '../../lib/strings'
import { AuthFrame } from './AuthFrame'
import { takeReturn } from './session'

/** Login form; afterwards the person goes back to where their session ended (their own only). */
export function LoginPage() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const nav = useNavigate()
  const qc = useQueryClient()
  const { data: auth } = useQuery({ queryKey: keys.auth, queryFn: api.authStatus, retry: false })
  const T = S.auth.login
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!username.trim() || !password) {
      setError(T.missing)
      return
    }
    setBusy(true)
    setError(null)
    try {
      const name = username.trim().toLowerCase()
      await api.login(name, password)
      qc.clear() // nothing cached from another account may show
      nav(takeReturn(name)?.path ?? '/chat', { replace: true })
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
      error={error}
      busy={busy}
      submit={T.submit}
      onSubmit={submit}
      switchTo={auth?.signup ? { prompt: T.newHere, label: T.create, to: '/signup' } : undefined}
    >
      <Field label={S.auth.username}>
        <Input
          autoComplete="username"
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          value={username}
          onChange={(e) => {
            setUsername(e.target.value)
            setError(null)
          }}
        />
      </Field>
      <Field label={S.auth.password}>
        <Input
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => {
            setPassword(e.target.value)
            setError(null)
          }}
        />
      </Field>
    </AuthFrame>
  )
}
