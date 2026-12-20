import { expect, test } from 'vitest'
import { settle, splitBlocks } from './blocks'

test('blank lines inside a fence do not split', () => {
  expect(splitBlocks('a\n\n```\nx\n\ny\n```\n\nb')).toEqual(['a', '```\nx\n\ny\n```', 'b'])
})

test('open fence and tables are held as plain text', () => {
  expect(settle('```py\nprint(1)')).toEqual({ text: '```py\nprint(1)', plain: true })
  expect(settle('| a | b |\n| - |')).toMatchObject({ plain: true })
})

test('unclosed emphasis, code and links are closed', () => {
  expect(settle('so **bold and *it').text).toBe('so **bold and *it***')
  expect(settle('run `ls').text).toBe('run `ls`')
  expect(settle('see [the docs](https://ex').text).toBe('see the docs')
  expect(settle('a [link').text).toBe('a link')
  expect(settle('fine **done** text')).toEqual({ text: 'fine **done** text', plain: false })
})
