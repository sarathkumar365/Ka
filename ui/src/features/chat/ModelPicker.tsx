import { useEffect, useState } from 'react'
import type { ModelList } from '../../lib/api'
import { Icon } from '../../core/Icon'
import { chipLabel, effortLabel, pickModel, shown, type Choice } from './modelChoice'
import { S } from '../../lib/strings'

/** The model button above the composer and its small menu: the offered models, then the thinking
 *  levels of the selected one. The choice stays local until the next send carries it. */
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
  if (open && disabled) setOpen(false) // a turn started: the menu must not pop back after it
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])
  if (!list?.enabled || !list.models.length) return null
  const now = shown(list, choice)
  const label = chipLabel(now.model, now.effort)
  const picked = now.model
  const efforts = picked ? picked.efforts.filter((e) => e !== 'none' || picked.can_turn_off) : []
  return (
    <>
      <button
        type="button"
        className="model-chip"
        disabled={disabled}
        aria-label={label}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
      >
        <span className="model-chip-name">{label.split(' · ')[0]}</span>
        {now.effort !== null && efforts.length > 0 && (
          <span className="model-chip-effort">{effortLabel(now.effort)}</span>
        )}
        <Icon name="chevronDown" size={14} />
      </button>
      {open && (
        <>
          <button className="pop-catch" aria-label={S.picker.close} onClick={() => setOpen(false)} />
          <div className="pop" role="dialog" aria-label={S.picker.title}>
            {list.models.map((m) => {
              const on = m.id === picked?.id
              return (
                <button
                  key={m.id}
                  type="button"
                  className="pop-item"
                  aria-pressed={on}
                  onClick={() => !on && onChange(pickModel(list, m.id))}
                >
                  <span>{m.name.replace(/^[^:/]+:\s+(?=\S)/, '')}</span>
                  {m.vision && (
                    <span className="pop-vision" title={S.picker.vision} aria-label={S.picker.vision}>
                      <Icon name="image" size={14} />
                    </span>
                  )}
                  <span className="pop-check">{on && <Icon name="check" size={16} />}</span>
                </button>
              )
            })}
            {picked && efforts.length > 0 && (
              <>
                <div className="pop-label">{S.picker.thinking}</div>
                <div className="pop-seg" role="group" aria-label={S.picker.thinking}>
                  {efforts.map((e) => (
                    <button
                      key={e}
                      type="button"
                      aria-pressed={e === now.effort}
                      onClick={() => onChange({ model: picked.id, effort: e })}
                    >
                      {effortLabel(e)}
                    </button>
                  ))}
                </div>
              </>
            )}
          </div>
        </>
      )}
    </>
  )
}
