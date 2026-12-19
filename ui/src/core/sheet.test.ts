/// <reference types="node" />
import { readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test } from 'vitest'
import * as core from './index'

// The living component sheet (context/design/components.html) must keep up with core.
const HERE = dirname(fileURLToPath(import.meta.url))
const SHEET = resolve(HERE, '../../../context/design/components.html')
const TOKENS = resolve(HERE, 'tokens.css')

/** Every line of a CSS file that declares a custom property, trimmed. */
const tokenLines = (css: string) =>
  css
    .split('\n')
    .map((l) => l.trim())
    .filter((l) => /--[\w-]+\s*:[^;]*;/.test(l))

const styleOf = (html: string) => [...html.matchAll(/<style>([\s\S]*?)<\/style>/g)].map((m) => m[1]).join('\n')

test('every core export has a block in the component sheet', () => {
  const sheet = readFileSync(SHEET, 'utf8')
  const missing = Object.keys(core).filter((n) => /^[A-Z]/.test(n) && !sheet.includes(`data-component="${n}"`))
  expect(missing).toEqual([])
})

test('the sheet uses the same token values as core/tokens.css', () => {
  const sheetStyle = styleOf(readFileSync(SHEET, 'utf8'))
  const lines = tokenLines(readFileSync(TOKENS, 'utf8'))
  expect(lines.length).toBeGreaterThan(10)
  expect(lines.filter((l) => !sheetStyle.includes(l))).toEqual([])
})
