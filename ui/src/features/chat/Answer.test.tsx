import { act, render, screen } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { Answer } from './Answer'

test('reply actions wait until the last word is on screen', () => {
  let queue: FrameRequestCallback[] = []
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => queue.push(cb))
  vi.stubGlobal('cancelAnimationFrame', () => {})
  vi.spyOn(performance, 'now').mockReturnValue(0)
  const text = Array.from({ length: 60 }, (_, i) => `w${i}`).join(' ')
  const { rerender } = render(<Answer text="w0 w1 " arriving actions={<button>Copy</button>} />)
  rerender(<Answer text={text} arriving={false} actions={<button>Copy</button>} />)
  expect(screen.queryByText('Copy')).toBeNull() // the answer arrived, the words have not
  for (const at of [1000, 2000, 3000]) {
    const now = queue
    queue = []
    act(() => now.forEach((cb) => cb(at)))
  }
  expect(screen.getByText('Copy')).toBeTruthy()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})
