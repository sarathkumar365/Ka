// @vitest-environment jsdom
import { renderHook } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { useClearOnChatChange } from './attachments'

test('picked files survive the new chat getting its id, and clear on a real chat change', () => {
  const clear = vi.fn()
  const { result, rerender } = renderHook(({ id }) => useClearOnChatChange(id, clear), {
    initialProps: { id: undefined as string | undefined },
  })
  clear.mockClear()
  result.current('C-new') // the first answer's conversation event
  rerender({ id: 'C-new' })
  expect(clear).not.toHaveBeenCalled()
  rerender({ id: 'C-other' })
  expect(clear).toHaveBeenCalledTimes(1)
})
