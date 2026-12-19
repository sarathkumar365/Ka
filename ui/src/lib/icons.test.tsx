import { render } from '@testing-library/react'
import { expect, test } from 'vitest'
import { ICON_NAMES, Icon } from './icons'

test('every icon name renders one svg with the ic class', () => {
  for (const name of ICON_NAMES) {
    const { container, unmount } = render(<Icon name={name} />)
    const svg = container.querySelector('svg')!
    expect(svg.classList.contains('ic')).toBe(true)
    expect(svg.getAttribute('width')).toBe('20')
    unmount()
  }
})

test('names the later tasks rely on exist', () => {
  for (const n of ['copy', 'check', 'edit', 'close', 'file', 'thumbsUp', 'thumbsDown', 'note']) {
    expect(ICON_NAMES).toContain(n)
  }
})
