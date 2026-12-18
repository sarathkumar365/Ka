import { useEffect, useState } from 'react'
import type { ModelList } from '../../lib/api'
import { Icon } from '../../lib/icons'
import { chipLabel, effortLabel, pickModel, shown, type Choice } from './modelChoice'

/** The chip above the composer and its sheet: the offered models, and under the selected one its
 *  thinking levels. The choice stays local until the next send carries it. */
export function ModelPicker({
  list,
  choice,
  onChange,
  disabled,
}: {
  list: ModelList | undefined
  choice: Choice
  onChange: (c: Choice) => void
  /** a turn is running: the chat's model cannot change under it */
  disabled: boolean
}) {
  const [open, setOpen] = useState(false)
  if (open && disabled) setOpen(false) // a turn started: the sheet must not pop back after it
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])
  if (!list?.enabled || !list.models.length) return null
  const now = shown(list, choice)
  return (
    <>
      <button
        type="button"
        className="model-chip"
        disabled={disabled}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => setOpen(true)}
      >
        {chipLabel(now.model, now.effort)}
      </button>
      {open && (
        <>
          <button className="scrim" data-open="true" aria-label="Close model picker" onClick={() => setOpen(false)} />
          <div className="sheet" role="dialog" aria-label="Model">
            {list.models.map((m) => {
              const picked = m.id === now.model?.id
              const efforts = m.efforts.filter((e) => e !== 'none' || m.can_turn_off)
              return (
                <div key={m.id} className="sheet-model">
                  <button
                    type="button"
                    className="sheet-name"
                    aria-pressed={picked}
                    onClick={() => !picked && onChange(pickModel(list, m.id))}
                  >
                    <span>{m.name}</span>
                    {m.vision && (
                      <span className="sheet-vision" title="Takes images" aria-label="takes images">
                        <Icon name="image" size={16} />
                      </span>
                    )}
                    {picked && <Icon name="check" />}
                  </button>
                  {picked && efforts.length > 0 && (
                    <div className="seg" role="group" aria-label="Thinking">
                      {efforts.map((e) => (
                        <button
                          key={e}
                          type="button"
                          aria-pressed={e === now.effort}
                          onClick={() => onChange({ model: m.id, effort: e })}
                        >
                          {effortLabel(e)}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </>
      )}
    </>
  )
}
