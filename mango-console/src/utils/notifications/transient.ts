export function createTransientFeedback<T>(present: (value: T | null) => void) {
  let timer: ReturnType<typeof setTimeout> | undefined
  let version = 0, disposed = false
  function cancel() { version++; clearTimeout(timer); timer = undefined }
  function clear() { cancel(); if (!disposed) present(null) }
  function show(value: T, durationMs: number) {
    if (disposed) return
    cancel()
    const current = version
    present(value)
    if (disposed || current !== version) return
    timer = setTimeout(() => {
      if (disposed || current !== version) return
      timer = undefined
      present(null)
    }, Math.max(0, durationMs))
  }
  function dispose() { clear(); disposed = true }
  return { show, clear, dispose }
}
