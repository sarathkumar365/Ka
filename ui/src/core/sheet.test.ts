/// <reference types="node" />
import { existsSync, readFileSync, readdirSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test } from 'vitest'
import * as core from './index'

// The living component sheet (context/design/components.html) must keep up with core.
const HERE = dirname(fileURLToPath(import.meta.url))
const SHEET = resolve(HERE, '../../../context/design/components.html')
const SHOTS = resolve(HERE, '../../../context/design/shots')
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

const SRC = resolve(HERE, '..')

const sourceFiles = (dir: string): string[] =>
  readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = resolve(dir, e.name)
    if (e.isDirectory()) return sourceFiles(p)
    return /\.(ts|tsx)$/.test(e.name) && !/\.test\.tsx?$/.test(e.name) ? [p] : []
  })

/** Class names (and `prefix-` stems of template classes) that code sets or looks up: string literals on lines that deal in classes. */
const classNamesInSources = (dir: string) => {
  const used = new Set<string>()
  for (const file of sourceFiles(dir)) {
    for (const line of readFileSync(file, 'utf8').split('\n')) {
      if (!/class|querySelector|closest\(|join\(|withIn\(/i.test(line)) continue
      for (const m of line.matchAll(/(["'`])((?:(?!\1).)*)\1/g)) {
        for (const tok of m[2].split(/[\s.[\]]+/)) {
          if (!tok) continue
          used.add(tok.includes('${') ? tok.slice(0, tok.indexOf('${')) + '*' : tok)
        }
      }
    }
  }
  return used
}

/** Every `.class` in the selectors of the given CSS files (comments, declarations and attribute strings dropped). */
const classSelectorsIn = (files: string[]) => {
  const found = new Set<string>()
  for (const file of files) {
    const css = readFileSync(file, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
    for (const m of css.matchAll(/([^{}]*)\{/g)) {
      const sel = m[1].trim()
      if (sel.startsWith('@')) continue
      for (const c of sel.replace(/\[[^\]]*\]/g, '').matchAll(/\.([A-Za-z_][\w-]*)/g)) found.add(c[1])
    }
  }
  return [...found].sort()
}

// Classes set only at runtime or by a library, not by a className string in our code.
const ALLOWED_DYNAMIC = new Set<string>([
  'arrive', // PendingPage: added for one fade when arriving from onboarding (`col page${arrive ? ' arrive' : ''}`)
  'in', // StepSend: `${showDone ? ' in' : ''}` on the ring count and the summary group
  'leaving', // StepSend and OnboardingPage: added while a step fades out
  'out', // StepSend: `${showDone ? ' out' : ''}` on the ring caption
])

test('every class rule in styles.css and core CSS is used by some component', () => {
  const used = classNamesInSources(SRC)
  // a template stem (`c-btn-${kind}`) covers every class that continues it, but only when it ends in - or _;
  // a bare stem (`page${x}`) must match a class exactly
  const stems = [...used].filter((u) => u.endsWith('*')).map((u) => u.slice(0, -1)).filter((u) => /[-_]$/.test(u))
  for (const u of used) if (u.endsWith('*')) used.add(u.slice(0, -1))
  const defined = classSelectorsIn(
    ['styles.css', 'core/tokens.css', 'core/base.css', 'core/controls.css', 'core/containers.css', 'app/shell.css'].map((f) => resolve(SRC, f)),
  )
  const dead = defined.filter((c) => !used.has(c) && !ALLOWED_DYNAMIC.has(c) && !stems.some((s) => c.startsWith(s)))
  expect(dead).toEqual([])
})

test('every section shot named in the sheet exists for both themes', () => {
  const sheet = readFileSync(SHEET, 'utf8')
  const shots = [...sheet.matchAll(/data-shot="([a-z-]+)"/g)].map((m) => m[1])
  expect(shots.length).toBeGreaterThanOrEqual(8)
  const missing = shots
    .flatMap((n) => ['dark', 'light'].map((t) => `${n}-${t}.png`))
    .filter((f) => !existsSync(join(SHOTS, f)))
  expect(missing).toEqual([])
})
