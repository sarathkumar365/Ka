import type { ComponentProps, ReactNode } from 'react'

const withIn = (className?: string) => (className ? `c-in ${className}` : 'c-in')

/** A labelled field: label, the control, then the hint or the error under it. */
export function Field({
  label,
  hint,
  error,
  children,
}: {
  label: string
  hint?: string
  error?: string
  children: ReactNode
}) {
  return (
    <label className="c-field" data-error={error ? true : undefined}>
      <span className="c-field-label">{label}</span>
      {children}
      {error ? (
        <span className="c-field-hint c-field-err">{error}</span>
      ) : (
        hint && <span className="c-field-hint">{hint}</span>
      )}
    </label>
  )
}

export function Input({ className, ...rest }: ComponentProps<'input'>) {
  return <input {...rest} className={withIn(className)} />
}

export function Textarea({ className, ...rest }: ComponentProps<'textarea'>) {
  return <textarea {...rest} className={withIn(className)} />
}

export function Select({ className, ...rest }: ComponentProps<'select'>) {
  return <select {...rest} className={withIn(className)} />
}
