// @vitest-environment jsdom
import { render, screen } from '@testing-library/react'
import { expect, test } from 'vitest'
import { SentAttachments } from './AttachmentChips'

test('with attachments off, a sent image shows as its name', () => {
  render(<SentAttachments items={[{ id: 'A-1', kind: 'image', name: 'p.jpg' }]} canShow={false} />)
  expect(screen.queryByRole('img')).toBeNull()
  expect(screen.queryByRole('link')).toBeNull()
  expect(screen.getByText('p.jpg')).toBeTruthy()
})
