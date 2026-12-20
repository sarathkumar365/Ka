import { useState } from 'react'
import { Icon } from '../../core'
import { S, toolDone } from '../../lib/strings'

function rows(result?: string): number | null {
  try {
    const v = JSON.parse(result ?? '')
    return Array.isArray(v) ? v.length : null
  } catch {
    return null
  }
}

export function ToolLine({ name, args, result }: { name: string; args: Record<string, unknown>; result?: string }) {
  const [open, setOpen] = useState(false)
  const n = rows(result)
  const label = toolDone(name) + (n === null ? '' : `, ${S.rows(n)}`)
  return (
    <div className="toolline">
      <button type="button" className="toolline-btn" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="chev" data-open={open}>
          <Icon name="chevron" size={16} />
        </span>
        <span>{label}</span>
      </button>
      {/* collapses with grid rows 0fr/1fr, 320ms, as in the design */}
      <div className="detailwrap" data-open={open}>
        <div>
          <div className="detail">
            {JSON.stringify(args)}
            {result !== undefined && `\n→ ${result.length > 600 ? result.slice(0, 600) + '…' : result}`}
          </div>
        </div>
      </div>
    </div>
  )
}
