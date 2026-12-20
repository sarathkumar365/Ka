import type { ModelList } from '../../lib/api'
import { Icon, Menu, MenuItem, MenuSeparator } from '../../core'
import { chipLabel, effortLabel, pickModel, shown, type Choice } from './modelChoice'
import { S } from '../../lib/strings'

/** The model button above the composer and its Menu: the offered models, then the thinking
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
  if (!list?.enabled || !list.models.length) return null
  const now = shown(list, choice)
  const label = chipLabel(now.model, now.effort)
  const picked = now.model
  const efforts = picked ? picked.efforts.filter((e) => e !== 'none' || picked.can_turn_off) : []
  return (
    // a turn starting remounts the Menu, so it closes and stays closed after the turn
    <div className="model-pick" key={disabled ? 'busy' : 'idle'}>
      <Menu
        label={S.picker.title}
        placement="above-start"
        trigger={({ open, toggle, ref }) => (
          <button
            ref={ref}
            type="button"
            className="model-chip"
            disabled={disabled}
            aria-label={label}
            aria-haspopup="menu"
            aria-expanded={open}
            onClick={toggle}
          >
            <span className="model-chip-name">{label.split(' · ')[0]}</span>
            {now.effort !== null && efforts.length > 0 && (
              <span className="model-chip-effort">{effortLabel(now.effort)}</span>
            )}
            <Icon name="chevronDown" size={14} />
          </button>
        )}
      >
        {list.models.map((m) => {
          const on = m.id === picked?.id
          return (
            <MenuItem key={m.id} checked={on} onSelect={() => !on && onChange(pickModel(list, m.id))}>
              <span className="model-name">{m.name.replace(/^[^:/]+:\s+(?=\S)/, '')}</span>
              {m.vision && (
                <span className="model-vision" title={S.picker.vision} aria-label={S.picker.vision}>
                  <Icon name="image" size={14} />
                </span>
              )}
            </MenuItem>
          )
        })}
        {picked && efforts.length > 0 && (
          <>
            <MenuSeparator />
            {/* pick-one items in a labelled group, so arrow keys reach them and the menu stays open */}
            <div className="model-thinking" role="group" aria-label={S.picker.thinking}>
              <span className="c-meta" aria-hidden="true">
                {S.picker.thinking}
              </span>
              <div className="model-levels">
                {efforts.map((e) => (
                  <MenuItem
                    key={e}
                    checked={e === now.effort}
                    keepOpen
                    onSelect={() => onChange({ model: picked.id, effort: e })}
                  >
                    {effortLabel(e)}
                  </MenuItem>
                ))}
              </div>
            </div>
          </>
        )}
      </Menu>
    </div>
  )
}
