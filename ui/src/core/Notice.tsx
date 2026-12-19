import type { ReactNode } from 'react'
import { Icon } from './Icon'

const ICON = { info: 'info', error: 'alert', ok: 'check' } as const

/** A message in the flow of a page. Errors announce at once (alert), the rest politely (status). */
export function Notice({
  tone = 'info',
  role,
  children,
}: {
  tone?: 'info' | 'error' | 'ok'
  role?: 'alert' | 'status'
  children: ReactNode
}) {
  return (
    <div className={`c-notice c-notice-${tone}`} role={role ?? (tone === 'error' ? 'alert' : 'status')}>
      <Icon name={ICON[tone]} size={16} />
      <div>{children}</div>
    </div>
  )
}
