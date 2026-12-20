import { fireEvent, render, screen } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { Button } from './Button'

test('a busy button is disabled, says busy, keeps its label slot, and ignores clicks', () => {
  const onClick = vi.fn()
  render(
    <Button kind="primary" busy busyLabel="Running" onClick={onClick}>
      Run now
    </Button>,
  )
  const b = screen.getByRole('button', { name: /Running/ })
  expect(b).toHaveProperty('disabled', true)
  expect(b.getAttribute('aria-busy')).toBe('true')
  expect(b.querySelector('.c-ring')).not.toBeNull()
  expect(b.textContent).toContain('Run now') // idle label kept (hidden) so the width holds
  fireEvent.click(b)
  expect(onClick).not.toHaveBeenCalled()
})

test('a button without an icon reserves the ring\'s place while idle, so busy does not widen it', () => {
  const { container, rerender } = render(<Button busyLabel="Saving">Save</Button>)
  expect(container.querySelector('.c-btn-lead')).not.toBeNull()
  rerender(
    <Button busy busyLabel="Saving">
      Save
    </Button>,
  )
  expect(container.querySelector('.c-btn-lead')).toBeNull()
  expect(container.querySelector('.c-ring')).not.toBeNull()
})
