import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { copyText } from './clipboard'

const realClipboard = Object.getOwnPropertyDescriptor(navigator, 'clipboard')
const realExec = document.execCommand

beforeEach(() => {
  Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true, writable: true })
})
afterEach(() => {
  if (realClipboard) Object.defineProperty(navigator, 'clipboard', realClipboard)
  else delete (navigator as { clipboard?: unknown }).clipboard
  document.execCommand = realExec
})

test('copyText uses the clipboard API when there is one', async () => {
  const writeText = vi.fn().mockResolvedValue(undefined)
  Object.assign(navigator, { clipboard: { writeText } })
  await copyText('hi')
  expect(writeText).toHaveBeenCalledWith('hi')
})

test('copyText falls back to execCommand without the clipboard API', async () => {
  document.execCommand = vi.fn().mockReturnValue(true)
  await copyText('hi')
  expect(document.execCommand).toHaveBeenCalledWith('copy')
})

test('copyText rejects when the fallback fails', async () => {
  document.execCommand = vi.fn().mockReturnValue(false)
  await expect(copyText('hi')).rejects.toThrow()
})

test('copyText falls back when the clipboard API refuses', async () => {
  const writeText = vi.fn().mockRejectedValue(new Error('not allowed'))
  Object.assign(navigator, { clipboard: { writeText } })
  document.execCommand = vi.fn().mockReturnValue(true)
  await copyText('hi')
  expect(document.execCommand).toHaveBeenCalledWith('copy')
})
