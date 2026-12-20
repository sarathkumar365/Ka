import { expect, test, vi } from 'vitest'
import { createFollower, nearBottom } from './follow'

test('follows only within 80px of the bottom', () => {
  expect(nearBottom({ scrollTop: 920, scrollHeight: 1500, clientHeight: 500 })).toBe(true) // 80 left
  expect(nearBottom({ scrollTop: 900, scrollHeight: 1500, clientHeight: 500 })).toBe(false) // 100 left
})

type Ro = { fire: () => void; watched: Element[] }

/** Stubs ResizeObserver and requestAnimationFrame; frames run only when the test flushes them. */
function stubs(): { ro: Ro; flush: () => void } {
  const ro: Ro = { fire: () => {}, watched: [] }
  let queue: FrameRequestCallback[] = []
  vi.stubGlobal(
    'ResizeObserver',
    class {
      constructor(cb: () => void) {
        ro.fire = cb
      }
      observe(t: Element) {
        ro.watched.push(t)
      }
      disconnect() {}
    },
  )
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => queue.push(cb))
  vi.stubGlobal('cancelAnimationFrame', () => {})
  const flush = () => {
    const now = queue
    queue = []
    now.forEach((cb) => cb(0))
  }
  return { ro, flush }
}

/** A scroller whose every scrollTop write is counted. */
function scroller(height = 900, client = 500) {
  let top = 0
  const writes: number[] = []
  const el = document.createElement('div')
  Object.defineProperty(el, 'scrollHeight', { value: height })
  Object.defineProperty(el, 'clientHeight', { value: client })
  Object.defineProperty(el, 'scrollTop', {
    get: () => top,
    set: (v: number) => {
      top = v
      writes.push(v)
    },
  })
  return { el, writes, read: (v: number) => (top = v) } // read: the reader moves it (no write counted)
}

test('follows growth at the bottom, once per frame', () => {
  const { ro, flush } = stubs()
  const { el, writes } = scroller()
  const f = createFollower(el, document.createElement('div'))
  ro.fire()
  ro.fire()
  flush()
  expect(writes).toEqual([900])
  expect(ro.watched).toHaveLength(2) // content and the scroller (the keyboard shrinks it)
  f.stop()
  vi.unstubAllGlobals()
})

test('scrolling up stops following until back at the bottom', () => {
  const { ro, flush } = stubs()
  const { el, writes, read } = scroller()
  const f = createFollower(el, document.createElement('div'))
  read(400)
  f.onScroll()
  read(300) // 100px from the end
  f.onScroll()
  expect(f.following()).toBe(false)
  ro.fire()
  flush()
  expect(writes).toEqual([])
  read(390) // 10px from the end
  f.onScroll()
  expect(f.following()).toBe(true)
  ro.fire()
  flush()
  expect(writes).toEqual([900])
  vi.unstubAllGlobals()
})

test('pin follows again after the reader scrolled up', () => {
  const { flush } = stubs()
  const { el, writes, read } = scroller()
  const f = createFollower(el, document.createElement('div'))
  read(400)
  f.onScroll()
  read(100)
  f.onScroll()
  f.pin()
  flush()
  expect(f.following()).toBe(true)
  expect(writes).toEqual([900])
  vi.unstubAllGlobals()
})
