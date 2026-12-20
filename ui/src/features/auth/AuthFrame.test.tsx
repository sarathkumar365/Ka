import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { expect, test } from 'vitest'
import { AuthFrame } from './AuthFrame'

function renderFrame({ busy, submit }: { busy: boolean; submit: string }) {
  render(
    <MemoryRouter>
      <AuthFrame label="Sign in" title="Welcome back" lead="Lead" error={null} busy={busy} submit={submit} onSubmit={() => {}}>
        <input aria-label="Username" />
      </AuthFrame>
    </MemoryRouter>,
  )
}

test('the sign-in button shows the busy rule while signing in', () => {
  renderFrame({ busy: true, submit: 'Sign in' })
  const b = screen.getByRole('button', { name: /One moment/ })
  expect(b.getAttribute('aria-busy')).toBe('true')
  expect(b.querySelector('.c-ring')).not.toBeNull()
})
