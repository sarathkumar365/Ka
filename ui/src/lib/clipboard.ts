// navigator.clipboard exists only on https or localhost; the installed app is sometimes opened over plain http on the home network
export async function copyText(text: string): Promise<void> {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text)
      return
    } catch {
      // refused (permission, no user gesture): try the textarea path
    }
  }
  const focused = document.activeElement as HTMLElement | null
  const box = document.createElement('textarea')
  box.value = text
  // not readOnly: iOS Safari does not select text in a readonly textarea, so nothing is copied
  box.setAttribute('aria-hidden', 'true')
  box.style.cssText = 'position:fixed;top:-1000px;left:0;opacity:0;font-size:16px' // 16px: no iOS zoom on focus
  document.body.appendChild(box)
  try {
    box.focus()
    box.select()
    box.setSelectionRange(0, text.length) // iOS ignores select() alone
    if (!document.execCommand('copy')) throw new Error('copy failed')
  } finally {
    box.remove()
    focused?.focus?.()
  }
}
