import { useCallback, useEffect, useRef, useState } from 'react'
import { api, errorText } from '../../lib/api'
import type { AttachmentRef } from './state'
import { S } from '../../lib/strings'

export const MAX_ATTACHMENTS = 4
/** What the picker offers; on iPhone image/* adds Take Photo and Photo Library to Choose File. */
export const ACCEPT = 'image/*,.heic,.heif,.pdf,.docx,.odt,.rtf,.txt,.md,.html,.htm,.csv,.tsv,.xlsx'

export type PendingAttachment = {
  key: string
  name: string
  kind: 'image' | 'document'
  previewUrl?: string
  ref?: AttachmentRef
  error?: string
}

/** Photos are shrunk in the browser: a 12 MP phone photo becomes a few hundred KB of JPEG, and
 *  Safari has already decoded HEIC, so the server never needs to. Non-images pass through. */
export async function resizeImage(file: File, maxSide = 2048): Promise<Blob> {
  if (!file.type.startsWith('image/') || typeof createImageBitmap !== 'function') return file
  let bitmap: ImageBitmap
  try {
    bitmap = await createImageBitmap(file)
  } catch {
    return file // the server says why it cannot take it
  }
  const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(bitmap.width * scale)
  canvas.height = Math.round(bitmap.height * scale)
  const g = canvas.getContext('2d')
  if (!g) return file
  g.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
  bitmap.close()
  const blob = await new Promise<Blob | null>((res) => canvas.toBlob(res, 'image/jpeg', 0.85))
  return blob ?? file
}

/** Whether a paste or drop may attach now. Not while the mic opens or records: one chip swaps
 *  the mic (its stop button) for the send button, and the recording could not be stopped. The
 *  paperclip is disabled then too. While the clip uploads it may: the words wait (KA-052). */
export function attachWhileDictating(state: string | undefined): boolean {
  return state !== 'starting' && state !== 'recording'
}

/** A dictated message arriving while files upload: wait for them, then send, or put the words
 *  in the box when one failed (send would drop that file, and the words must not be lost). */
export function dictationAction(uploading: boolean, failed: boolean): 'send' | 'wait' | 'fill' {
  if (uploading) return 'wait'
  return failed ? 'fill' : 'send'
}

/** Dictated words waiting for files still uploading (KA-052). They belong to the chat they were
 *  spoken in: a chat change drops them, a second clip joins them, and a typed send takes them
 *  (`take`) so they are not sent twice. When the uploads end they are sent, or put in the box
 *  through `fill` if one failed. */
export function useHeldDictation(
  chatId: string | undefined,
  uploading: boolean,
  failed: boolean,
  send: (text: string) => void,
  fill: (text: string) => void,
) {
  const held = useRef<string | null>(null)
  const live = useRef({ uploading, failed, send, fill })
  useEffect(() => {
    live.current = { uploading, failed, send, fill }
  })
  const owner = useRef(chatId)
  useEffect(() => {
    if (owner.current !== chatId) held.current = null // before the release below: never post elsewhere
    owner.current = chatId
  }, [chatId])
  const resolve = useCallback((text: string) => {
    const now = dictationAction(live.current.uploading, live.current.failed)
    if (now === 'wait') held.current = held.current ? `${held.current} ${text}` : text
    else if (now === 'send') live.current.send(text)
    else live.current.fill(text)
  }, [])
  useEffect(() => {
    const text = held.current
    if (text === null || uploading) return
    held.current = null
    resolve(text)
  }, [uploading, resolve])
  const take = useCallback(() => {
    const text = held.current
    held.current = null
    return text
  }, [])
  return { onText: resolve, take }
}

/** Files in a paste or a drop; text and links in the same transfer are left to the input. */
export function filesFrom(dt: DataTransfer | null): File[] {
  if (!dt) return []
  return Array.from(dt.items ?? [])
    .filter((i) => i.kind === 'file')
    .flatMap((i) => {
      const f = i.getAsFile()
      return f ? [f] : []
    })
}

/** The server refuses a message over this many characters (KA-054). */
export const PASTE_LIMIT = 8000

/** A paste over the limit becomes a text file instead of a refused message. */
export function pastedFile(text: string): File | null {
  if (text.length <= PASTE_LIMIT) return null
  return new File([text], S.pastedFile, { type: 'text/plain' })
}

const jpegName = (name: string) => name.replace(/\.[^.]+$/, '') + '.jpg'

/** A file picked in one chat must never post into another, so picks clear when the chat changes.
 *  Not when the chat just started gets its id from the first answer: files picked while that
 *  answer streams belong to it. Call the returned `adopt(id)` on that conversation event. */
export function useClearOnChatChange(id: string | undefined, clear: () => void) {
  const owner = useRef<string | null>(id ?? null)
  useEffect(() => {
    const now = id ?? null
    if (now !== owner.current) clear()
    owner.current = now
  }, [id, clear])
  return useCallback((newId: string) => {
    owner.current = newId
  }, [])
}

/** Picked files upload at once, so the upload overlaps typing; send carries only their ids. */
export function useAttachments(onTooMany: () => void) {
  const [items, setItems] = useState<PendingAttachment[]>([])

  const update = (key: string, patch: Partial<PendingAttachment>) =>
    setItems((xs) => xs.map((x) => (x.key === key ? { ...x, ...patch } : x)))

  const count = useRef(0) // items held now; read in pick without putting side effects in setState
  useEffect(() => {
    count.current = items.length
  }, [items])

  const pick = useCallback(
    (files: File[]) => {
      const room = Math.max(MAX_ATTACHMENTS - count.current, 0)
      if (files.length > room) onTooMany()
      const picked = files.slice(0, room).map((file) => {
        const kind: PendingAttachment['kind'] = file.type.startsWith('image/') ? 'image' : 'document'
        const item: PendingAttachment = {
          key: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
          name: file.name || 'file',
          kind,
          previewUrl: kind === 'image' ? URL.createObjectURL(file) : undefined,
        }
        return { file, item }
      })
      count.current += picked.length
      setItems((xs) => [...xs, ...picked.map((p) => p.item)])
      for (const { file, item } of picked) {
        void (async () => {
          try {
            const blob = item.kind === 'image' ? await resizeImage(file) : file
            const name = blob !== file && blob.type === 'image/jpeg' ? jpegName(item.name) : item.name
            update(item.key, { ref: await api.uploadAttachment(blob, name) })
          } catch (e) {
            update(item.key, { error: errorText(e) })
          }
        })()
      }
    },
    [onTooMany],
  )

  // object URLs are kept for the page's life: revoking them here would blank a thumbnail React
  // may still paint once; a few per chat are cheap
  const remove = useCallback((key: string) => setItems((xs) => xs.filter((x) => x.key !== key)), [])
  const clear = useCallback(() => setItems([]), [])

  const uploading = items.some((x) => !x.ref && !x.error)
  const failed = items.some((x) => x.error)
  const refs = items.flatMap((x) => (x.ref ? [x.ref] : []))
  return { items, pick, remove, clear, uploading, failed, refs }
}
