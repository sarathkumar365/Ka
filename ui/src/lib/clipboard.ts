// navigator.clipboard exists only on https or localhost; the installed app is sometimes opened over plain http on the home network
export async function copyText(text: string): Promise<void> {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text)
    return
  }
  const box = document.createElement('textarea')
  box.value = text
  box.readOnly = true
  box.style.cssText = 'position:fixed;top:-1000px;left:0;opacity:0'
  document.body.appendChild(box)
  try {
    box.select()
    box.setSelectionRange(0, text.length) // iOS ignores select() alone
    if (!document.execCommand('copy')) throw new Error('copy failed')
  } finally {
    box.remove()
  }
}
