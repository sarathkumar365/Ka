import { useState } from 'react'
import { Button, EmptyState, Loading, Notice, PageHeader } from '../../core'
import { errorText } from '../../lib/api'
import { S } from '../../lib/strings'
import { NewTaskForm } from './NewTaskForm'
import { TaskRow } from './TaskRow'
import { useLoops } from './useLoops'

export function LoopsPage() {
  const { list } = useLoops()
  const [now] = useState(() => new Date())
  const [adding, setAdding] = useState(false)
  const T = S.loops
  const tasks = list.data ?? []
  return (
    <div className="col page page-stack">
      <PageHeader
        title={T.title}
        sub={T.sub}
        action={
          <Button kind="primary" icon="plus" onClick={() => setAdding(!adding)} aria-expanded={adding}>
            {T.newTask}
          </Button>
        }
      />
      {adding && <NewTaskForm onDone={() => setAdding(false)} />}
      {list.isLoading && <Loading label={T.loading} />}
      {list.error && <Notice tone="error">{errorText(list.error)}</Notice>}
      {!list.isLoading && !list.error && tasks.length === 0 && <EmptyState icon="loop" tone="grey" title={T.emptyTitle} body={T.emptyBody} />}
      {tasks.length > 0 && (
        <div className="tasks">
          {tasks.map((t) => (
            <TaskRow key={t.id} t={t} now={now} />
          ))}
        </div>
      )}
    </div>
  )
}
