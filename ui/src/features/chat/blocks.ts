/**
 * A reply is drawn block by block so a finished paragraph never re-renders while the next one
 * arrives (KA-064). Only the last block is still open; `settle` makes it safe to draw half-written.
 */

const FENCE = /^\s*(```|~~~)/

/** Splits at blank lines outside a code fence. The same split is used while the reply arrives
 *  and once it is done, so nothing reflows when it finishes. */
export function splitBlocks(text: string): string[] {
  const blocks: string[] = []
  let current: string[] = []
  let inFence = false
  for (const line of text.split('\n')) {
    if (FENCE.test(line)) inFence = !inFence
    if (!inFence && line.trim() === '') {
      if (current.length) blocks.push(current.join('\n'))
      current = []
    } else current.push(line)
  }
  if (current.length) blocks.push(current.join('\n'))
  return blocks
}

/**
 * The last block as it can be drawn now. A code block or table still open is `plain`: shown as
 * text until it closes, so it does not flip into a different element mid-word. Otherwise
 * unfinished `**`, `*` and `` ` `` are closed and an unfinished link shows as its words.
 */
export function settle(block: string): { text: string; plain: boolean } {
  const lines = block.split('\n')
  const fences = lines.filter((l) => FENCE.test(l)).length
  const filled = lines.filter((l) => l.trim() !== '')
  if (fences % 2 === 1 || (filled.length > 0 && filled.every((l) => l.trimStart().startsWith('|')))) {
    return { text: block, plain: true }
  }
  let text = block.replace(/\[([^\]]*)\]\([^)]*$/, '$1').replace(/\[([^\]]*)$/, '$1')
  const open: string[] = []
  let code = false
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (c === '`') {
      code = !code
      continue
    }
    if (code || c !== '*') continue
    const lineStart = i === 0 || text[i - 1] === '\n'
    if (lineStart && text[i + 1] === ' ') continue // a list bullet, not emphasis
    const mark = text[i + 1] === '*' ? '**' : '*'
    if (open.at(-1) === mark) open.pop()
    else open.push(mark)
    i += mark.length - 1
  }
  if (code) text += '`'
  return { text: text + open.reverse().join(''), plain: false }
}
