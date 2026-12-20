import type { ReactNode } from 'react'
import { Icon } from './Icon'

/** A native checkbox with Ka's box drawn over it. */
export function Checkbox({
  checked,
  onChange,
  label,
  disabled,
}: {
  checked: boolean
  onChange: (v: boolean) => void
  label: ReactNode
  disabled?: boolean
}) {
  return (
    <label className="c-check" data-disabled={disabled || undefined}>
      <input type="checkbox" checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
      <span className="c-check-box" aria-hidden="true">
        <Icon name="check" size={12} />
      </span>
      <span>{label}</span>
    </label>
  )
}

/** An on/off switch. Without onClick it only shows the state (aria-disabled). */
export function Switch({
  on,
  label,
  onClick,
  describedBy,
  title,
}: {
  on: boolean
  label: string
  onClick?: () => void
  describedBy?: string
  /** A hover hint for mouse users, e.g. why a read-only switch cannot be changed. */
  title?: string
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={label}
      className="c-switch"
      aria-disabled={!onClick || undefined}
      aria-describedby={describedBy}
      title={title}
      onClick={onClick}
    >
      <span />
    </button>
  )
}

/** A row of mutually exclusive options; the picked one is pressed. */
export function Segmented<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string
  options: { value: T; label: string }[]
  value: T | null
  onChange: (v: T) => void
}) {
  return (
    <div className="c-seg" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} type="button" aria-pressed={value === o.value} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  )
}
