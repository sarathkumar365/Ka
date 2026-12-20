import { render } from '@testing-library/react'
import { expect, test } from 'vitest'
import { Markdown } from './Markdown'

test('HTML, scripts and javascript: links render inert', () => {
  const { container } = render(
    <Markdown text={'<script>alert(1)</script>\n\n<img src=x onerror=alert(1)>\n\n[x](javascript:alert(1))'} />,
  )
  expect(container.querySelector('script')).toBeNull()
  expect(container.querySelector('img')).toBeNull()
  for (const a of container.querySelectorAll('a')) {
    expect(a.getAttribute('href') ?? '').not.toMatch(/^javascript:/i)
  }
})

test('GFM tables render as a table', () => {
  const { container } = render(<Markdown text={'| a | b |\n|---|---|\n| 1 | 2 |'} />)
  expect(container.querySelector('table')).not.toBeNull()
})

test('Markdown images are not loaded from outside servers', () => {
  const { container } = render(<Markdown text={'![x](https://evil.example/?d=secret)'} />)
  expect(container.querySelector('img')).toBeNull()
})

test('while arriving, unclosed emphasis renders closed and finished blocks keep their nodes', () => {
  const { container, rerender } = render(<Markdown arriving text={'Done para.\n\nstill **typ'} />)
  expect(container.querySelector('strong')?.textContent).toBe('typ')
  const first = container.querySelector('p')
  rerender(<Markdown arriving text={'Done para.\n\nstill **typing** more'} />)
  expect(container.querySelector('p')).toBe(first)
  expect(container.querySelector('.md')?.hasAttribute('data-done')).toBe(false)
})

test('an open code fence shows as plain text until it closes, with no copy button', () => {
  const { container } = render(<Markdown arriving text={'Code:\n\n```py\nprint(1)'} />)
  expect(container.querySelector('.codeblock')).toBeNull()
  expect(container.textContent).toContain('print(1)')
})

test('a closed code block keeps its bar from the moment it closes, so nothing shifts at the end', () => {
  const { container, rerender } = render(<Markdown arriving text={'```py\nprint(1)\n```\n\nThen more'} />)
  expect(container.querySelector('.codeblock-bar')).not.toBeNull()
  const bar = container.querySelector('.codeblock-bar')
  rerender(<Markdown text={'```py\nprint(1)\n```\n\nThen more text.'} />)
  expect(container.querySelector('.codeblock-bar')).toBe(bar)
})
