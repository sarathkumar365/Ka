import { useState } from 'react'
import { Icon } from '../../lib/icons'

const LABELS: Record<string, string> = {
  finance_summary: 'Looked at your spending',
  finance_search_transactions: 'Searched transactions',
  finance_sum_transactions: 'Added up transactions',
  finance_list_statements: 'Listed statements',
  profile_search_conversations: 'Searched past chats',
  profile_work_history: 'Read your jobs',
  profile_get: 'Read your profile',
  profile_propose_change: 'Proposed a change',
  jobs_find_postings: 'Searched job postings',
  propose_memory: 'Suggested a memory',
  remember: 'Saved a memory',
  read_memory: 'Read a memory',
  profile_search: 'Searched your records',
  loops_schedule_task: 'Proposed a scheduled task',
  finance_import_statement: 'Prepared a statement import',
  // names before the finance_ prefix, still in older saved chats
  search_transactions: 'Searched transactions',
  sum_transactions: 'Added up transactions',
  list_statements: 'Listed statements',
  import_statement: 'Prepared a statement import',
  // names before the profile_ prefix, still in older saved chats
  search_conversations: 'Searched past chats',
  get_jobs: 'Read your jobs',
  get_profile: 'Read your profile',
  propose_change: 'Proposed a change',
}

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
  const label = (LABELS[name] ?? `Used ${name}`) + (n === null ? '' : `, ${n} row${n === 1 ? '' : 's'}`)
  return (
    <div className="toolline">
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="chev" data-open={open}>
          <Icon name="chevron" />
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
