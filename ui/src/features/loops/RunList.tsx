import { useQuery } from '@tanstack/react-query'
import { Chip } from '../../core'
import { api, keys, type TaskRun } from '../../lib/api'
import { S } from '../../lib/strings'

const TONE: Record<TaskRun['status'], 'sage' | 'err' | 'grey'> = { ok: 'sage', failed: 'err', stopped: 'grey', skipped: 'grey', running: 'grey' }

export function RunList({ taskId }: { taskId: string }) {
  const { data = [], isLoading } = useQuery({ queryKey: keys.runs(taskId), queryFn: () => api.loopRuns(taskId) })
  if (isLoading) return null
  if (!data.length) return <div className="c-meta">{S.loops.noRuns}</div>
  return (
    <ul className="runlist">
      {data.map((r) => (
        <li key={r.id}>
          <span className="c-meta runlist-time">{r.started_at.slice(0, 16).replace('T', ' ')}</span>
          <Chip tone={TONE[r.status]}>{r.status}</Chip>
          {r.reason && <span className="c-meta">{r.reason}</span>}
          <span className="c-meta">{S.loops.runMeta(r.model_calls, r.tool_calls, r.cost_usd)}</span>
        </li>
      ))}
    </ul>
  )
}
