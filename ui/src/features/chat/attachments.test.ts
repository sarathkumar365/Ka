// @vitest-environment jsdom
import { renderHook } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { dictationAction, filesFrom, useClearOnChatChange } from './attachments'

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

test('pasted or dropped files are picked; pasted text is not', () => {
  const img = new File(['x'], 'image.png', { type: 'image/png' })
  const fileItem = { kind: 'file', getAsFile: () => img }
  const textItem = { kind: 'string', getAsFile: () => null }
  expect(filesFrom({ items: [textItem, fileItem] } as unknown as DataTransfer)).toEqual([img])
  expect(filesFrom({ items: [textItem] } as unknown as DataTransfer)).toEqual([])
  expect(filesFrom(null)).toEqual([])
})

test('a dictated message waits for uploads and never drops the words', () => {
  expect(dictationAction(true, false)).toBe('wait')
  expect(dictationAction(false, false)).toBe('send')
  expect(dictationAction(false, true)).toBe('fill')
})
