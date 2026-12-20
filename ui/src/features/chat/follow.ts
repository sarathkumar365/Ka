type Scroll = { scrollTop: number; scrollHeight: number; clientHeight: number }

/** The reader is at (or close to) the end of the thread, so new text may pull the view down. */
export function nearBottom(el: Scroll, slack = 80): boolean {
  return el.scrollHeight - el.scrollTop - el.clientHeight <= slack
}

export type Follower = {
  /** call from the scroller's scroll event */
  onScroll(): void
  /** follow again and keep the end in view: on send and when a chat opens */
  pin(): void
  following(): boolean
  stop(): void
}

/**
 * The one owner of the thread's scroll position (KA-064: three writers used to fight). It keeps
 * the end in view while the reader is there: every write is instant (no smooth scroll while
 * text grows) and happens at most once per animation frame. Scrolling up to read stops it;
 * coming back within 80px of the end starts it again. A ResizeObserver on the content and on the
 * scroller (the keyboard shrinks it) asks for the writes.
 */
export function createFollower(scroller: HTMLElement, content: HTMLElement): Follower {
  let following = true
  let lastTop = scroller.scrollTop
  let frame = 0
  const write = () => {
    frame = 0
    if (!following) return
    scroller.scrollTop = scroller.scrollHeight
    lastTop = scroller.scrollTop
  }
  const schedule = () => {
    if (following && !frame) frame = requestAnimationFrame(write)
  }
  const ro = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(schedule)
  ro?.observe(content)
  ro?.observe(scroller)
  return {
    onScroll() {
      const top = scroller.scrollTop
      // only an upward move by the reader unfollows; our own writes only ever move down
      if (top < lastTop - 2) following = nearBottom(scroller)
      else if (nearBottom(scroller)) following = true
      lastTop = top
    },
    pin() {
      following = true
      schedule()
    },
    following: () => following,
    stop() {
      ro?.disconnect()
      if (frame) cancelAnimationFrame(frame)
    },
  }
}
