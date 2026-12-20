import { type ComponentProps, createContext, type ReactNode, useContext, useId } from 'react'

const withIn = (className?: string) => (className ? `c-in ${className}` : 'c-in')

const FieldContext = createContext<{ invalid: boolean; describedBy?: string }>({ invalid: false })

/** What a control inside a Field passes on: aria-invalid, and aria-describedby for the error or hint. A caller's own values win. */
function useFieldProps(own: { 'aria-invalid'?: ComponentProps<'input'>['aria-invalid']; 'aria-describedby'?: string }) {
  const { invalid, describedBy } = useContext(FieldContext)
  return { 'aria-invalid': own['aria-invalid'] ?? (invalid || undefined), 'aria-describedby': own['aria-describedby'] ?? describedBy }
}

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
  const noteId = useId()
  const note = error ?? hint
  return (
    <FieldContext.Provider value={{ invalid: !!error, describedBy: note ? noteId : undefined }}>
      <label className="c-field" data-error={error ? true : undefined}>
        <span className="c-field-label">{label}</span>
        {children}
        {note && (
          <span id={noteId} className={error ? 'c-field-hint c-field-err' : 'c-field-hint'}>
            {note}
          </span>
        )}
      </label>
    </FieldContext.Provider>
  )
}

export function Input({ className, ...rest }: ComponentProps<'input'>) {
  return <input {...rest} {...useFieldProps(rest)} className={withIn(className)} />
}

export function Textarea({ className, ...rest }: ComponentProps<'textarea'>) {
  return <textarea {...rest} {...useFieldProps(rest)} className={withIn(className)} />
}

export function Select({ className, ...rest }: ComponentProps<'select'>) {
  return <select {...rest} {...useFieldProps(rest)} className={withIn(className)} />
}
