import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { Markdown } from './Markdown'

test('a fenced code block in a reply has a copy button that copies only the code', async () => {
  const writeText = vi.fn().mockResolvedValue(undefined)
  Object.assign(navigator, { clipboard: { writeText } })
  render(<Markdown text={'Run this:\n\n```bash\nuv run pytest\n```'} />)
  fireEvent.click(screen.getByRole('button', { name: 'Copy code' }))
  await waitFor(() => expect(writeText).toHaveBeenCalledWith('uv run pytest'))
  expect(await screen.findByRole('button', { name: 'Copied' })).toBeTruthy()
})
