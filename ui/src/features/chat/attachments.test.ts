// @vitest-environment jsdom
import { act, renderHook } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import {
  attachWhileDictating,
  dictationAction,
  filesFrom,
  pastedFile,
  useClearOnChatChange,
  useHeldDictation,
} from './attachments'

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

test('dictated words wait for uploads in their own chat, never another, and are never lost', () => {
  const send = vi.fn()
  const fill = vi.fn()
  const { result, rerender } = renderHook((p) => useHeldDictation(p.chat, p.uploading, false, send, fill), {
    initialProps: { chat: 'C-1' as string | undefined, uploading: true },
  })
  act(() => result.current.onText('first'))
  act(() => result.current.onText('second')) // a second clip while the photo still uploads
  expect(send).not.toHaveBeenCalled()
  rerender({ chat: 'C-1', uploading: false })
  expect(send).toHaveBeenCalledWith('first second')

  send.mockClear()
  rerender({ chat: 'C-1', uploading: true })
  act(() => result.current.onText('for C-1'))
  rerender({ chat: 'C-2', uploading: false }) // switching chats clears the uploads too
  expect(send).not.toHaveBeenCalled()

  rerender({ chat: 'C-2', uploading: true })
  act(() => result.current.onText('spoken'))
  expect(result.current.take()).toBe('spoken') // a typed send takes the waiting words with it
  rerender({ chat: 'C-2', uploading: false })
  expect(send).not.toHaveBeenCalled()
})

test('no paste or drop while the mic records: its stop button must stay', () => {
  expect(attachWhileDictating(undefined)).toBe(true)
  expect(attachWhileDictating('idle')).toBe(true)
  expect(attachWhileDictating('starting')).toBe(false)
  expect(attachWhileDictating('recording')).toBe(false)
  expect(attachWhileDictating('sending')).toBe(true) // words wait for the upload (KA-052)
})

test('pastes over the limit become a text file, the limit itself does not', () => {
  expect(pastedFile('x'.repeat(8000))).toBeNull()
  const f = pastedFile('x'.repeat(8001))!
  expect([f.name, f.type, f.size]).toEqual(['Pasted text.txt', 'text/plain', 8001])
})
