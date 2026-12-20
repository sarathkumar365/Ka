import { fireEvent, render, screen } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { Menu, MenuItem } from './Menu'

const trigger = ({ toggle, ref, open }: { toggle: () => void; ref: React.Ref<HTMLButtonElement>; open: boolean }) => (
  <button ref={ref} aria-expanded={open} onClick={toggle}>
    More
  </button>
)

test('a menu opens from its button, Escape closes it and focus returns to the button', () => {
  render(
    <Menu label="Task actions" trigger={trigger}>
      <MenuItem onSelect={() => {}}>Pause</MenuItem>
    </Menu>,
  )
  const btn = screen.getByRole('button', { name: 'More' })
  expect(screen.queryByRole('menuitem', { name: 'Pause' })).toBeNull()
  fireEvent.click(btn)
  expect(document.activeElement).toBe(screen.getByRole('menuitem', { name: 'Pause' }))
  fireEvent.keyDown(document, { key: 'Escape' })
  expect(screen.queryByRole('menu')).toBeNull()
  expect(document.activeElement).toBe(btn)
})

test('choosing an item runs it, closes the menu and returns focus; a click outside also closes it', () => {
  const onSelect = vi.fn()
  render(
    <Menu label="Task actions" trigger={trigger}>
      <MenuItem onSelect={onSelect}>Pause</MenuItem>
    </Menu>,
  )
  const btn = screen.getByRole('button', { name: 'More' })
  fireEvent.click(btn)
  fireEvent.click(screen.getByRole('menuitem', { name: 'Pause' }))
  expect(onSelect).toHaveBeenCalledOnce()
  expect(screen.queryByRole('menu')).toBeNull()
  expect(document.activeElement).toBe(btn)
  fireEvent.click(btn)
  fireEvent.mouseDown(document.body)
  expect(screen.queryByRole('menu')).toBeNull()
})

test('a pick-one menu opens on the checked item; Home and End jump to the first and last', () => {
  render(
    <Menu label="Thinking" trigger={trigger}>
      <MenuItem checked={false} onSelect={() => {}}>Low</MenuItem>
      <MenuItem checked onSelect={() => {}}>Medium</MenuItem>
      <MenuItem checked={false} onSelect={() => {}}>High</MenuItem>
    </Menu>,
  )
  fireEvent.click(screen.getByRole('button', { name: 'More' }))
  expect(document.activeElement).toBe(screen.getByRole('menuitemradio', { name: 'Medium' }))
  fireEvent.keyDown(document.activeElement!, { key: 'End' })
  expect(document.activeElement).toBe(screen.getByRole('menuitemradio', { name: 'High' }))
  fireEvent.keyDown(document.activeElement!, { key: 'Home' })
  expect(document.activeElement).toBe(screen.getByRole('menuitemradio', { name: 'Low' }))
})
