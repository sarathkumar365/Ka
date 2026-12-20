import { useState } from 'react'
import { Card, Icon, Ring } from '../../core'
import { S } from '../../lib/strings'
import type { Step } from './activity'
import { Markdown } from './Markdown'
import { ToolLine } from './ToolLine'

/** One raised pill per turn under the person's message: the Ring and current step while Ka works
 *  (loading rule L1, the only loading mark in chat), then a summary that opens to every step. */
export function ActivityRow({ steps, running, status }: { steps: Step[]; running: boolean; status: string }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="activity" role={running ? 'status' : undefined} aria-label={running ? S.replying : undefined}>
      <button
        type="button"
        className="activity-pill"
        aria-expanded={open}
        aria-label={steps.length ? `${status}. ${S.showSteps}` : status}
        disabled={!steps.length}
        onClick={() => setOpen(!open)}
      >
        {running ? (
          <Ring size={28} />
        ) : (
          <span className="c-tile c-tile-grey c-tile-sm chev" data-open={open}>
            <Icon name="chevron" size={16} />
          </span>
        )}
        <span>{status}</span>
      </button>
      <div className="detailwrap" data-open={open}>
        <div>
          <Card className="activity-steps">
            {steps.map(({ item, index }) =>
              item.kind === 'tool' ? (
                <ToolLine key={index} name={item.name} args={item.args} result={item.result} />
              ) : item.kind === 'assistant' ? (
                <Markdown key={index} text={item.text} />
              ) : null,
            )}
          </Card>
        </div>
      </div>
    </div>
  )
}
