import { createContext, type KeyboardEvent, type ReactNode, type Ref, useContext, useEffect, useRef, useState } from 'react'
import { Icon, type IconName } from './Icon'

const MenuContext = createContext<() => void>(() => {})

/**
 * A pop-up list of actions. The caller draws the trigger button and passes `ref` to it; the menu
 * renders nothing while closed, focuses the checked item on open (else the first), moves with the
 * arrow keys, Home and End, and closes on Escape, an outside click, Tab, or after an item is
 * chosen, returning focus to the trigger.
 */
export function Menu({
  label,
  trigger,
  children,
  placement = 'below-end',
}: {
  label: string
  trigger: (p: { open: boolean; toggle: () => void; ref: Ref<HTMLButtonElement> }) => ReactNode
  children: ReactNode
  placement?: 'below-end' | 'above-start'
}) {
  const [open, setOpen] = useState(false)
  const wrap = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  const list = useRef<HTMLDivElement>(null)

  const close = (returnFocus: boolean) => {
    setOpen(false)
    if (returnFocus) button.current?.focus()
  }

  useEffect(() => {
    if (!open) return
    const first = list.current?.querySelector<HTMLElement>('[aria-checked="true"]') ?? list.current?.querySelector<HTMLElement>('[role^="menuitem"]')
    first?.focus()
    const onKey = (e: globalThis.KeyboardEvent) => {
      if (e.key === 'Escape') close(true)
    }
    const onDown = (e: Event) => {
      if (!wrap.current?.contains(e.target as Node)) close(false)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onDown)
    document.addEventListener('touchstart', onDown)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('touchstart', onDown)
    }
  }, [open])

  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === 'Tab') return close(false)
    const items = [...(list.current?.querySelectorAll<HTMLElement>('[role^="menuitem"]') ?? [])]
    const at = items.indexOf(document.activeElement as HTMLElement)
    const n = items.length
    const to = ({ ArrowDown: (at + 1) % n, ArrowUp: (at - 1 + n) % n, Home: 0, End: n - 1 } as Record<string, number>)[e.key]
    if (to === undefined) return
    e.preventDefault()
    items[to]?.focus()
  }

  return (
    <div className="c-menu-wrap" ref={wrap}>
      {trigger({ open, toggle: () => setOpen((o) => !o), ref: button })}
      {open && (
        <MenuContext.Provider value={() => close(true)}>
          <div className={`c-menu c-menu-${placement}`} role="menu" aria-label={label} ref={list} onKeyDown={onKeyDown}>
            {children}
          </div>
        </MenuContext.Provider>
      )}
    </div>
  )
}

/** One action in a Menu. `checked` (even false) makes it a pick-one item with a check on the chosen one;
 *  `keepOpen` leaves the menu open after it is chosen (a setting picked among others, like a thinking level). */
export function MenuItem({
  icon,
  danger,
  checked,
  keepOpen,
  onSelect,
  children,
}: {
  icon?: IconName
  danger?: boolean
  checked?: boolean
  keepOpen?: boolean
  onSelect: () => void
  children: ReactNode
}) {
  const close = useContext(MenuContext)
  return (
    <button
      type="button"
      role={checked === undefined ? 'menuitem' : 'menuitemradio'}
      aria-checked={checked}
      className={danger ? 'c-menu-item c-menu-danger' : 'c-menu-item'}
      onClick={() => {
        onSelect()
        if (!keepOpen) close()
      }}
    >
      {icon && <Icon name={icon} size={16} />}
      <span className="c-grow">{children}</span>
      {checked && <Icon name="check" size={16} />}
    </button>
  )
}

export function MenuSeparator() {
  return <hr className="c-menu-sep" />
}
