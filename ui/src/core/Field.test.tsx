import { render, screen } from '@testing-library/react'
import { expect, test } from 'vitest'
import { Field, Input } from './Field'

test('a field error marks the control invalid and points at the error; a hint is described too', () => {
  const { rerender } = render(
    <Field label="Email" error="Enter a full email address.">
      <Input defaultValue="sam@" />
    </Field>,
  )
  const input = screen.getByRole('textbox')
  expect(input.getAttribute('aria-invalid')).toBe('true')
  const target = document.getElementById(input.getAttribute('aria-describedby')!)
  expect(target?.textContent).toBe('Enter a full email address.')
  rerender(
    <Field label="Email" hint="Shown in Loops.">
      <Input defaultValue="" />
    </Field>,
  )
  expect(screen.getByRole('textbox').getAttribute('aria-invalid')).toBeNull()
  expect(document.getElementById(screen.getByRole('textbox').getAttribute('aria-describedby')!)?.textContent).toBe('Shown in Loops.')
})

test("a caller's own aria-invalid wins over the field's", () => {
  render(
    <Field label="Email" error="Wrong.">
      <Input aria-invalid="false" />
    </Field>,
  )
  expect(screen.getByRole('textbox').getAttribute('aria-invalid')).toBe('false')
})
