import type { FormEvent, ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Button, Notice } from '../../core'
import { S } from '../../lib/strings'
import { STEPS } from './rules'

export function Progress({ current }: { current: number }) {
  return (
    <div className="row progress" style={{ gap: 12 }}>
      <div className="row" style={{ gap: 6 }}>
        {STEPS.map((l, i) => (
          <div key={l} className="dot" data-on={i <= current} data-current={i === current} />
        ))}
      </div>
      <div className="steplabel" aria-live="polite">
        {S.auth.step(current + 1, STEPS.length)}
        <span className="vh">: {STEPS[current]}</span>
      </div>
    </div>
  )
}

/** Screens shown before sign-in: the app's header and screen frame, with an onboarding page in it,
 * so nothing moves when the signed-in app takes over. */
export function AuthFrame(props: {
  label: string
  title: string
  lead: string
  step?: number
  error: string | null
  busy: boolean
  submit: string
  onSubmit: (e: FormEvent) => void
  /** The way to the other screen: sign-up links to sign-in and back. */
  switchTo?: { prompt: string; label: string; to: string }
  children: ReactNode
}) {
  return (
    <div className="app">
      <header className="bar">
        <div className="row">
          <Link className="textbtn wordmark" to="/welcome" aria-label={S.auth.home}>
            {S.auth.wordmark}
          </Link>
        </div>
      </header>
      <main className="screen">
        <form className="col page onboarding auth" onSubmit={props.onSubmit} aria-label={props.label} noValidate>
          {props.step !== undefined && <Progress current={props.step} />}
          <div className="step">
            <h1>{props.title}</h1>
            <p className="lead">{props.lead}</p>
            {props.children}
            {props.error && <Notice tone="error">{props.error}</Notice>}
          </div>
          <Button className="auth-submit" kind="primary" type="submit" busy={props.busy} busyLabel={S.auth.wait}>
            {props.submit}
          </Button>
          {props.switchTo && (
            <p className="authswitch">
              {props.switchTo.prompt} <Link to={props.switchTo.to}>{props.switchTo.label}</Link>
            </p>
          )}
        </form>
      </main>
    </div>
  )
}
