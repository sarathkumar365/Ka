import { useState } from 'react'
import { Icon } from '../../lib/icons'
import { S } from '../../lib/strings'
import type { Step } from './activity'
import { Markdown } from './Markdown'
import { ThinkingRing } from './ThinkingRing'
import { ToolLine } from './ToolLine'

/** One row per turn under the person's message: the ring and current step while Ka works, then a
 *  summary that opens to every step. */
export function ActivityRow({ steps, running, status }: { steps: Step[]; running: boolean; status: string }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="activity" role={running ? 'status' : undefined} aria-label={running ? S.replying : undefined}>
      <button
        type="button"
        aria-expanded={open}
        aria-label={steps.length ? `${status}. ${S.showSteps}` : status}
        disabled={!steps.length}
        onClick={() => setOpen(!open)}
      >
        <span className="ringslot">
          {running ? (
            <ThinkingRing size={32} />
          ) : (
            <span className="chev" data-open={open}>
              <Icon name="chevron" />
            </span>
          )}
        </span>
        <span>{status}</span>
      </button>
      <div className="detailwrap" data-open={open}>
        <div>
          <div className="steps">
            {steps.map(({ item, index }) =>
              item.kind === 'tool' ? (
                <ToolLine key={index} name={item.name} args={item.args} result={item.result} />
              ) : item.kind === 'assistant' ? (
                <Markdown key={index} text={item.text} />
              ) : null,
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
