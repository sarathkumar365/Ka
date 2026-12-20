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

/** The body of the rule that starts with `selector {` at the start of a line. */
const blockOf = (css: string, selector: string) => {
  const start = css.indexOf(`\n${selector} {`)
  expect(start, `${selector} block`).toBeGreaterThanOrEqual(0)
  return css.slice(start, css.indexOf('\n}', start))
}

test('every core export has a block in the component sheet', () => {
  const sheet = readFileSync(SHEET, 'utf8')
  const missing = Object.keys(core).filter((n) => /^[A-Z]/.test(n) && !sheet.includes(`data-component="${n}"`))
  expect(missing).toEqual([])
})

test('the sheet uses the same token values as core/tokens.css, in the same theme block', () => {
  const sheetStyle = styleOf(readFileSync(SHEET, 'utf8'))
  const tokens = '\n' + readFileSync(TOKENS, 'utf8')
  for (const selector of [':root, [data-theme="dark"]', '[data-theme="light"]']) {
    const lines = tokenLines(blockOf(tokens, selector))
    expect(lines.length, selector).toBeGreaterThan(5)
    const sheetBlock = blockOf('\n' + sheetStyle, selector)
    expect(lines.filter((l) => !sheetBlock.includes(l)), selector).toEqual([])
  }
})

/** Top-level rules of a CSS file (comments dropped), each a `selector { ... }` or an `@media { ... }` chunk. */
const rulesOf = (css: string) => {
  const rules: string[] = []
  let depth = 0
  let start = 0
  const text = css.replace(/\/\*[\s\S]*?\*\//g, '')
  for (let i = 0; i < text.length; i++) {
    if (text[i] === '{') depth++
    if (text[i] === '}' && --depth === 0) {
      rules.push(text.slice(start, i + 1).trim())
      start = i + 1
    }
  }
  return rules
}

test('the sheet pastes every rule of the core stylesheets verbatim', () => {
  const sheetStyle = styleOf(readFileSync(SHEET, 'utf8'))
  for (const file of ['base.css', 'controls.css', 'containers.css', '../app/shell.css']) {
    const rules = rulesOf(readFileSync(resolve(HERE, file), 'utf8'))
    expect(rules.length, file).toBeGreaterThan(5)
    expect(rules.filter((r) => !sheetStyle.includes(r)), file).toEqual([])
  }
})
