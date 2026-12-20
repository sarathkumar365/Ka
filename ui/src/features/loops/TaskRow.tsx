import { useState } from 'react'
import { Button, Chip, IconButton, Menu, MenuItem, MenuSeparator, Notice, Row, Tile } from '../../core'
import { errorText, type LoopTask } from '../../lib/api'
import { S } from '../../lib/strings'
import { canGoDirect, describeTrigger, nextRunLabel } from './loops'
import { RunList } from './RunList'
import { useLoops } from './useLoops'

export function TaskRow({ t, now }: { t: LoopTask; now: Date }) {
  const { update, remove, run, runningId } = useLoops()
  const T = S.loops
  const [open, setOpen] = useState(false)
  const running = runningId === t.id
  // The newest finished action decides: a failure shows until a later action succeeds. Hiding the panel clears them all so Hide runs always works.
  const latest = [update, run, remove].filter((m) => m.error || m.isSuccess).sort((a, b) => b.submittedAt - a.submittedAt)[0]
  const error = latest?.error
  const shown = open || !!error
  const active = t.status === 'active'
  const mutating = update.isPending || remove.isPending || run.isPending
  const hideOrShow = () => {
    if (shown) {
      update.reset()
      run.reset()
      remove.reset()
    }
    setOpen(!shown)
  }
  const toggleMode = () => {
    const next = t.mode === 'shadow' ? 'direct' : 'shadow'
    if (next === 'direct' && !window.confirm(T.confirmDirect)) return
    update.mutate({ id: t.id, body: { mode: next } })
  }
  return (
    <div className="task">
      <Row className="task-row">
        <Tile icon="loop" tone={active ? 'lapis' : 'grey'} />
        <div className="c-grow">
          <div className="c-ell task-name">{t.name}</div>
          <div className="c-meta c-ell">
            {describeTrigger(t.trigger)} · {T.next}: {nextRunLabel(t, now)} · {T.last}: {t.last_run ? t.last_run.status : T.never}
          </div>
        </div>
        <div className="task-chips">
          <Chip tone={active ? 'sage' : 'grey'} dot>
            {active ? T.active : T.paused}
          </Chip>
          {t.mode === 'shadow' && <Chip tone="lapis">{T.shadow}</Chip>}
        </div>
        <Button size="sm" icon="play" busy={running} busyLabel={T.run.busy} disabled={mutating && !running} onClick={() => run.mutate(t.id)}>
          {T.run.label}
        </Button>
        <Menu
          label={T.actions(t.name)}
          trigger={({ open: expanded, toggle, ref }) => (
            <IconButton ref={ref} icon="more" label={T.actions(t.name)} aria-haspopup="menu" aria-expanded={expanded} onClick={toggle} />
          )}
        >
          <MenuItem icon={active ? 'pause' : 'play'} onSelect={() => update.mutate({ id: t.id, body: { status: active ? 'paused' : 'active' } })}>
            {active ? T.pause : T.resume}
          </MenuItem>
          <MenuItem icon={t.mode === 'shadow' ? 'edit' : 'inbox'} onSelect={toggleMode}>
            {t.mode === 'shadow' ? T.allowDirect : T.backToShadow}
          </MenuItem>
          <MenuItem icon="list" onSelect={hideOrShow}>
            {shown ? T.hideRuns : T.showRuns}
          </MenuItem>
          {t.kind !== 'builtin' && (
            <>
              <MenuSeparator />
              <MenuItem icon="trash" danger onSelect={() => window.confirm(T.confirmDelete(t.name)) && remove.mutate(t.id)}>
                {T.delete}
              </MenuItem>
            </>
          )}
        </Menu>
      </Row>
      {shown && (
        <div className="task-panel">
          {error && <Notice tone="error">{errorText(error)}</Notice>}
          {t.brief && t.kind === 'agent' && <div className="c-meta">{t.brief}</div>}
          <div className="c-meta">
            {T.record(t.approved, t.rejected)}
            {canGoDirect(t) && ` · ${T.couldGoDirect}`}
          </div>
          <RunList taskId={t.id} />
        </div>
      )}
    </div>
  )
}
