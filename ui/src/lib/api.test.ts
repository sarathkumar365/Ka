import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, GENERIC, NetworkError, api, detailText, errorText } from './api'
import { streamChat } from './stream'

const reply = (status: number, body: string, type = 'application/json') =>
  vi.stubGlobal('fetch', vi.fn(async () => new Response(body, { status, headers: { 'content-type': type } })))

afterEach(() => vi.unstubAllGlobals())

describe('errorText', () => {
  it('shows a failed body check as its first message, without the validator prefix', () => {
    const body = { detail: [{ msg: 'Value error, x' }, { msg: 'Value error, y' }] }
    expect(detailText(body, 'fallback')).toBe('x')
    expect(errorText(new ApiError(422, 'x'))).toBe('x')
  })

  it('shows a refusal as the server wrote it, from a real response', async () => {
    reply(409, JSON.stringify({ detail: 'This message was already sent.' }))
    const e = await api.conversations().catch((x) => x)
    expect(errorText(e)).toBe('This message was already sent.')
  })

  it('hides a server failure, even one with an HTML body', async () => {
    reply(500, '<html>Traceback</html>', 'text/html')
    const e = await api.conversations().catch((x) => x)
    expect(e).toBeInstanceOf(ApiError)
    expect(errorText(e)).toBe(GENERIC)
  })

  it('says the connection was lost only when fetch itself failed', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('Failed to fetch'))))
    const e = await api.conversations().catch((x) => x)
    expect(e).toBeInstanceOf(NetworkError)
    expect(errorText(e)).toBe('Connection lost.')
    const s = await streamChat({ conversation_id: null, text: 'x' }, vi.fn(), new AbortController().signal).catch((x) => x)
    expect(errorText(s)).toBe('Connection lost.')
    expect(errorText(new TypeError("Cannot read properties of undefined (reading 'x')"))).toBe(GENERIC)
  })

  it('never shows anything else: strings, plain objects, browser errors', () => {
    expect(errorText('boom')).toBe(GENERIC)
    expect(errorText({})).toBe(GENERIC)
    expect(errorText(new DOMException('mic', 'NotAllowedError'))).toBe(GENERIC)
    expect(errorText(new Error('Cannot read properties of undefined'))).toBe(GENERIC)
  })

  it('the chat stream turns a too-long 422 into readable copy, not [object Object]', async () => {
    const msg = 'That message is too long (8,000 characters at most). Attach it as a file instead.'
    reply(422, JSON.stringify({ detail: [{ msg: `Value error, ${msg}`, type: 'value_error' }] }))
    const e = await streamChat({ conversation_id: null, text: 'x' }, vi.fn(), new AbortController().signal).catch((x) => x)
    expect(errorText(e)).toBe(msg)
  })
})
