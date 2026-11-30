export async function writeClipboardText(value: string): Promise<void> {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(value)
    return
  }
  const previous = document.activeElement
  const field = document.createElement('textarea')
  field.value = value
  field.className = 'mango-clipboard-copy-field'
  field.setAttribute('readonly', '')
  document.body.appendChild(field)
  try {
    field.select()
    if (!document.execCommand('copy')) throw Error('Clipboard unavailable')
  } finally {
    field.value = ''
    field.remove()
    if (previous instanceof HTMLElement && previous.isConnected) previous.focus()
  }
}
